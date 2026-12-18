"""Loads Excel files into BigQuery: python load.py

DATA_DIR (a local folder or gs://bucket) holds two directories, and each fills its own dataset:
  mother_matrix/  the "Mother Matrix" and "Cross Category" sheets, in one file or in two
  av/             the AV files that the mother matrix links to, one table per file
File names start with a country code, such as IN_Mother_Matrix.xlsx. Headers must be in row 1. Loading a file again replaces its table.
"""
import io
import os
import re
from pathlib import PurePosixPath
from urllib.parse import unquote

import fsspec
import pandas as pd
from dotenv import load_dotenv
from google.cloud import bigquery
from openpyxl import load_workbook

load_dotenv()
MATRIX_DATASET = os.getenv("BQ_MATRIX_DATASET", "product_matrix")
AV_DATASET = os.getenv("BQ_AV_DATASET", "product_av")
FS, DATA_DIR = fsspec.core.url_to_fs(os.getenv("DATA_DIR", "sample"))
client = bigquery.Client(project=os.environ["GOOGLE_CLOUD_PROJECT"],
                         location=os.getenv("BQ_LOCATION", "asia-south1"))


def clean(name):
    return re.sub(r"\W+", "_", str(name)).strip("_").lower()


def table_name(file):
    """ "../av/IN_AV_Laundry.xlsx" becomes "in_av_laundry"."""
    return clean(PurePosixPath(unquote(str(file)).replace("\\", "/")).stem)


def country_of(file):
    """File names start with a country code: IN_Mother_Matrix.xlsx, IN_AV_Laundry.xlsx."""
    code = table_name(file).split("_")[0]
    if not re.fullmatch("[a-z]{2,3}", code) or code == "av":
        raise ValueError("the file name must start with a country code, such as IN_.")
    return code


def read(content, sheet=0):
    df = pd.read_excel(io.BytesIO(content), sheet_name=sheet, keep_default_na=False, na_values=[""])
    df.columns = [clean(c) for c in df.columns]
    df["excel_row"] = df.index + 2
    return df.dropna(how="all", subset=df.columns[:-1])


def save(df, dataset, table):
    df = df.convert_dtypes()
    for column in df.select_dtypes("object"):  # Numbers mixed with text
        df[column] = df[column].map(str, na_action="ignore").astype("string")
    config = bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE")
    client.create_dataset(dataset, exists_ok=True)
    client.load_table_from_dataframe(df, f"{client.project}.{dataset}.{table}", job_config=config).result()


def load_mother_matrix(content, country):
    df = read(content, "Mother Matrix")
    sheet = load_workbook(io.BytesIO(content))["Mother Matrix"]
    column = list(df.columns).index("link_to_av") + 1
    links = [sheet.cell(r, column).hyperlink for r in df["excel_row"]]
    # Use the file behind the hyperlink, or the text in the cell if there is none.
    files = [link.target if link and link.target else text for link, text in zip(links, df["link_to_av"])]
    names = [table_name(f) if pd.notna(f) else None for f in files]
    # A link without a country code means a file of the same country.
    df["av_table"] = [n if n is None or n.startswith(f"{country}_") else f"{country}_{n}" for n in names]
    # A class starts at its index row and ends before the next class in the same AV file.
    df["first_row"] = df["index_row"].fillna(2)
    following = df.sort_values("first_row").groupby("av_table")["first_row"].shift(-1)
    df["last_row"] = following.sub(1).fillna(1_048_576)
    save(df, MATRIX_DATASET, f"{country}_mother_matrix")


def load(folder, file, content):
    country = country_of(file)
    if folder == "av":
        return save(read(content), AV_DATASET, table_name(file))
    sheets = pd.ExcelFile(io.BytesIO(content)).sheet_names
    if not {"Mother Matrix", "Cross Category"} & set(sheets):
        raise ValueError('it needs a sheet named "Mother Matrix" or "Cross Category".')
    if "Mother Matrix" in sheets:
        load_mother_matrix(content, country)
    if "Cross Category" in sheets:
        save(read(content, "Cross Category"), MATRIX_DATASET, f"{country}_cross_category")


if __name__ == "__main__":
    for folder in ("mother_matrix", "av"):
        for path in FS.glob(f"{DATA_DIR}/{folder}/*.xlsx"):
            load(folder, path, FS.cat_file(path))
            print("Loaded", path)
