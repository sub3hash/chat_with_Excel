"""Loads Excel files into BigQuery: python load.py

DATA_DIR holds two directories, mother_matrix/ and av/. It can be a local folder or gs://bucket.
Headers must be in row 1. Loading a file again replaces its table.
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
DATASET = os.getenv("BQ_DATASET", "product_matrix")
FS, DATA_DIR = fsspec.core.url_to_fs(os.getenv("DATA_DIR", "sample"))
client = bigquery.Client(project=os.environ["GOOGLE_CLOUD_PROJECT"],
                         location=os.getenv("BQ_LOCATION", "asia-south1"))


def clean(name):
    return re.sub(r"\W+", "_", str(name)).strip("_").lower()


def av_table(file):
    """ "../av/AV_Laundry.xlsx" becomes "av_laundry". Used for files and links, so that they match."""
    name = clean(PurePosixPath(unquote(str(file)).replace("\\", "/")).stem)
    return name if name.startswith("av_") else f"av_{name}"


def read(content, sheet=0):
    df = pd.read_excel(io.BytesIO(content), sheet_name=sheet, keep_default_na=False, na_values=[""])
    df.columns = [clean(c) for c in df.columns]
    df["excel_row"] = df.index + 2
    return df.dropna(how="all", subset=df.columns[:-1])


def save(df, table):
    df = df.convert_dtypes()
    for column in df.select_dtypes("object"):  # Numbers mixed with text
        df[column] = df[column].map(str, na_action="ignore").astype("string")
    config = bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE")
    client.load_table_from_dataframe(df, f"{client.project}.{DATASET}.{table}", job_config=config).result()


def load_mother_matrix(content):
    df = read(content, "Mother Matrix")
    sheet = load_workbook(io.BytesIO(content))["Mother Matrix"]
    column = list(df.columns).index("link_to_av") + 1
    links = [sheet.cell(r, column).hyperlink for r in df["excel_row"]]
    # Use the file behind the hyperlink, or the text in the cell if there is none.
    files = [link.target if link and link.target else text for link, text in zip(links, df["link_to_av"])]
    df["av_table"] = [av_table(f) if pd.notna(f) else None for f in files]
    # A class starts at its index row and ends before the next class in the same AV file.
    df["first_row"] = df["index_row"].fillna(2)
    following = df.sort_values("first_row").groupby("av_table")["first_row"].shift(-1)
    df["last_row"] = following.sub(1).fillna(1_048_576)
    save(df, "mother_matrix")
    save(read(content, "Cross Category"), "cross_category")


def load(folder, file, content):
    client.create_dataset(DATASET, exists_ok=True)
    if folder == "mother_matrix":
        load_mother_matrix(content)
    else:
        save(read(content), av_table(file))


if __name__ == "__main__":
    for folder in ("mother_matrix", "av"):
        for path in FS.glob(f"{DATA_DIR}/{folder}/*.xlsx"):
            load(folder, path, FS.cat_file(path))
            print("Loaded", path)
