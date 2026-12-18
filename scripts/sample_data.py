"""Made-up product data for the sample files. No real products."""

# (segment, product class, frequency, [(attribute, allowed values, unit)])
CLASSES = [
    ("Kitchen Appliances", "Refrigerators", "Monthly", [
        ("Capacity", ['190', '253', '330', '450'], 'L'),
        ("Energy Rating", ['2', '3', '4', '5'], 'Star'),
        ("Door Type", ['Single', 'Double', 'Side-by-side'], None),
        ("Color", ['Silver', 'Black', 'Red'], None),
    ]),
    ("Kitchen Appliances", "Microwave Ovens", "Quarterly", [
        ("Capacity", ['20', '25', '30'], 'L'),
        ("Type", ['Solo', 'Grill', 'Convection'], None),
        ("Power", ['800', '900', '1200'], 'W'),
        ("Color", ['Black', 'White'], None),
    ]),
    ("Kitchen Appliances", "Mixer Grinders", "Quarterly", [
        ("Power", ['500', '750', '1000'], 'W'),
        ("Number of Jars", ['2', '3', '4'], 'pcs'),
        ("Speed Settings", ['3', '5'], None),
    ]),
    ("Kitchen Appliances", "Dishwashers", "Quarterly", [
        ("Place Settings", ['8', '12', '14'], 'sets'),
        ("Energy Rating", ['3', '4', '5'], 'Star'),
        ("Type", ['Freestanding', 'Built-in'], None),
        ("Color", ['Silver', 'White'], None),
    ]),
    ("Kitchen Appliances", "Induction Cooktops", "Quarterly", [
        ("Power", ['1400', '1800', '2100'], 'W'),
        ("Control Type", ['Touch', 'Push Button'], None),
        ("Color", ['Black'], None),
    ]),
    ("Kitchen Appliances", "Electric Kettles", "Half-yearly", [
        ("Capacity", ['1.0', '1.5', '1.8'], 'L'),
        ("Power", ['1500', '1800'], 'W'),
        ("Body Material", ['Steel', 'Plastic', 'Glass'], None),
    ]),
    ("Kitchen Appliances", "Toasters", "Yearly", [
        ("Number of Slices", ['2', '4'], 'pcs'),
        ("Power", ['750', '850', '1500'], 'W'),
        ("Color", ['Black', 'Silver'], None),
    ]),
    ("Kitchen Appliances", "Air Fryers", "Monthly", [
        ("Capacity", ['3.5', '4.5', '6.0'], 'L'),
        ("Power", ['1400', '1500', '1800'], 'W'),
        ("Control Type", ['Dial', 'Touch'], None),
    ]),
    ("Kitchen Appliances", "Water Purifiers", "Monthly", [
        ("Capacity", ['7', '8', '10'], 'L'),
        ("Purification Type", ['RO', 'UV', 'RO + UV'], None),
        ("Color", ['Black', 'White'], None),
    ]),
    ("Home Comfort", "Air Conditioners", "Monthly", [
        ("Capacity", ['1.0', '1.5', '2.0'], 'Ton'),
        ("Energy Rating", ['3', '4', '5'], 'Star'),
        ("Type", ['Split', 'Window'], None),
        ("Coil Material", ['Copper', 'Aluminium'], None),
        ("Color", ['White'], None),
    ]),
    ("Home Comfort", "Ceiling Fans", "Half-yearly", [
        ("Sweep", ['900', '1200', '1400'], 'mm'),
        ("Energy Rating", ['1', '3', '5'], 'Star'),
        ("Color", ['White', 'Brown', 'Ivory'], None),
    ]),
    ("Home Comfort", "Air Purifiers", "Quarterly", [
        ("Coverage Area", ['200', '400', '600'], 'sq ft'),
        ("Filter Type", ['HEPA', 'Activated Carbon'], None),
        ("Noise Level", ['25', '40', '55'], 'dB'),
    ]),
    ("Home Comfort", "Air Coolers", "Half-yearly", [
        ("Capacity", ['20', '40', '70'], 'L'),
        ("Type", ['Personal', 'Desert', 'Tower'], None),
        ("Color", ['White', 'Grey'], None),
    ]),
    ("Home Comfort", "Room Heaters", "Yearly", [
        ("Power", ['1000', '1500', '2000'], 'W'),
        ("Type", ['Fan', 'Oil Filled', 'Quartz'], None),
        ("Color", ['Black', 'White'], None),
    ]),
    ("Home Comfort", "Water Heaters", "Half-yearly", [
        ("Capacity", ['3', '10', '15', '25'], 'L'),
        ("Energy Rating", ['3', '4', '5'], 'Star'),
        ("Type", ['Instant', 'Storage'], None),
    ]),
    ("Home Comfort", "Dehumidifiers", "Yearly", [
        ("Capacity", ['10', '20', '30'], 'L per day'),
        ("Coverage Area", ['150', '300', '500'], 'sq ft'),
    ]),
    ("Laundry", "Washing Machines", "Monthly", [
        ("Capacity", ['6.5', '7.0', '8.0', '9.0'], 'kg'),
        ("Load Type", ['Top', 'Front', 'Semi-automatic'], None),
        ("Energy Rating", ['3', '4', '5'], 'Star'),
        ("Spin Speed", ['700', '1200', '1400'], 'rpm'),
    ]),
    ("Laundry", "Dryers", "Yearly", [
        ("Capacity", ['7.0', '8.0'], 'kg'),
        ("Type", ['Vented', 'Heat Pump'], None),
    ]),
    ("Laundry", "Washer Dryers", "Quarterly", [
        ("Capacity", ['8.0', '9.0', '10.5'], 'kg'),
        ("Energy Rating", ['4', '5'], 'Star'),
        ("Spin Speed", ['1200', '1400'], 'rpm'),
    ]),
    ("Laundry", "Steam Irons", "Half-yearly", [
        ("Power", ['1200', '1600', '2400'], 'W'),
        ("Soleplate", ['Ceramic', 'Non-stick', 'Steel'], None),
        ("Color", ['Blue', 'White'], None),
    ]),
    ("Laundry", "Garment Steamers", "Yearly", [
        ("Power", ['1300', '1600', '2000'], 'W'),
        ("Type", ['Handheld', 'Upright'], None),
    ]),
    ("Electronics", "Televisions", "Weekly", [
        ("Screen Size", ['32', '43', '55', '65'], 'inch'),
        ("Resolution", ['HD', 'Full HD', '4K'], None),
        ("Panel Type", ['LED', 'QLED', 'OLED'], None),
        ("Energy Rating", ['2', '3', '4'], 'Star'),
    ]),
    ("Electronics", "Soundbars", "Quarterly", [
        ("Power", ['80', '160', '300'], 'W'),
        ("Channels", ['2.0', '2.1', '5.1'], None),
        ("Connectivity", ['Bluetooth', 'HDMI ARC', 'Optical'], None),
    ]),
    ("Electronics", "Projectors", "Quarterly", [
        ("Brightness", ['500', '2000', '3500'], 'lumens'),
        ("Resolution", ['HD', 'Full HD', '4K'], None),
        ("Connectivity", ['HDMI', 'Wi-Fi', 'Bluetooth'], None),
    ]),
    ("Electronics", "Headphones", "Weekly", [
        ("Type", ['In-ear', 'On-ear', 'Over-ear'], None),
        ("Connectivity", ['Wired', 'Bluetooth'], None),
        ("Battery Life", ['20', '40', '60'], 'hours'),
    ]),
    ("Electronics", "Smart Speakers", "Monthly", [
        ("Power", ['5', '15', '30'], 'W'),
        ("Connectivity", ['Wi-Fi', 'Bluetooth'], None),
        ("Color", ['Black', 'White', 'Blue'], None),
    ]),
    ("Electronics", "Tablets", "Weekly", [
        ("Screen Size", ['8.7', '10.4', '11', '12.4'], 'inch'),
        ("Storage", ['64', '128', '256'], 'GB'),
        ("Connectivity", ['Wi-Fi', 'Wi-Fi + 5G'], None),
    ]),
    ("Home Care", "Vacuum Cleaners", "Quarterly", [
        ("Power", ['600', '1200', '1600'], 'W'),
        ("Type", ['Canister', 'Stick', 'Handheld'], None),
        ("Filter Type", ['HEPA', 'Cloth'], None),
    ]),
    ("Home Care", "Robot Vacuums", "Monthly", [
        ("Battery Life", ['90', '120', '180'], 'minutes'),
        ("Function", ['Dry', 'Wet and Dry'], None),
        ("Connectivity", ['Wi-Fi'], None),
    ]),
    ("Home Care", "Pressure Washers", "Yearly", [
        ("Power", ['1400', '1800', '2200'], 'W'),
        ("Pressure", ['100', '130', '150'], 'bar'),
    ]),
    ("Personal Care", "Hair Dryers", "Quarterly", [
        ("Power", ['1200', '1600', '2200'], 'W'),
        ("Speed Settings", ['2', '3'], None),
        ("Color", ['Black', 'Pink'], None),
    ]),
    ("Personal Care", "Trimmers", "Monthly", [
        ("Battery Life", ['45', '90', '120'], 'minutes'),
        ("Length Settings", ['10', '20', '40'], None),
        ("Charging Type", ['USB-C', 'Adapter'], None),
    ]),
    ("Personal Care", "Electric Toothbrushes", "Half-yearly", [
        ("Battery Life", ['14', '30'], 'days'),
        ("Cleaning Modes", ['2', '3', '5'], None),
        ("Color", ['White', 'Black', 'Pink'], None),
    ]),
    ("Personal Care", "Hair Straighteners", "Half-yearly", [
        ("Plate Material", ['Ceramic', 'Titanium'], None),
        ("Max Temperature", ['200', '230'], 'deg C'),
        ("Color", ['Black', 'Pink'], None),
    ]),
]

# (attribute, class 1, class 2, relationship, remarks)
CROSS = [
    ('Energy Rating', 'Refrigerators', 'Air Conditioners', 'Comparable', 'Same star scale; classes allow different ratings'),
    ('Energy Rating', 'Washing Machines', 'Televisions', 'Comparable', 'Same star scale; classes allow different ratings'),
    ('Capacity', 'Washing Machines', 'Dryers', 'Same unit', 'Both in kg; match the dryer capacity to the washer'),
    ('Capacity', 'Refrigerators', 'Microwave Ovens', 'Same unit', 'Both in L, but not used as substitutes'),
    ('Capacity', 'Refrigerators', 'Air Conditioners', 'Different unit', 'L against Ton; do not compare the values'),
    ('Power', 'Microwave Ovens', 'Mixer Grinders', 'Same unit', 'Both in W'),
    ('Power', 'Mixer Grinders', 'Soundbars', 'Not comparable', 'Motor power against audio output, although both are in W'),
    ('Color', 'Refrigerators', 'Microwave Ovens', 'Shared values', 'Black is available in both'),
    ('Color', 'Air Conditioners', 'Ceiling Fans', 'Shared values', 'White is available in both'),
    ('Energy Rating', 'Dishwashers', 'Washing Machines', 'Same unit', 'Both in Star'),
    ('Energy Rating', 'Water Heaters', 'Air Conditioners', 'Same unit', 'Both in Star'),
    ('Capacity', 'Washer Dryers', 'Washing Machines', 'Same unit', 'Both in kg'),
    ('Capacity', 'Air Fryers', 'Microwave Ovens', 'Same unit', 'Both in L'),
    ('Capacity', 'Electric Kettles', 'Water Purifiers', 'Same unit', 'Both in L'),
    ('Capacity', 'Air Coolers', 'Air Conditioners', 'Different unit', 'L against Ton; do not compare the values'),
    ('Capacity', 'Dehumidifiers', 'Air Coolers', 'Different unit', 'L per day against L; do not compare the values'),
    ('Coverage Area', 'Air Purifiers', 'Dehumidifiers', 'Same unit', 'Both in sq ft'),
    ('Power', 'Induction Cooktops', 'Electric Kettles', 'Same unit', 'Both in W'),
    ('Power', 'Toasters', 'Air Fryers', 'Same unit', 'Both in W'),
    ('Power', 'Steam Irons', 'Garment Steamers', 'Same unit', 'Both in W'),
    ('Power', 'Vacuum Cleaners', 'Pressure Washers', 'Same unit', 'Both in W'),
    ('Power', 'Room Heaters', 'Hair Dryers', 'Same unit', 'Both in W'),
    ('Power', 'Soundbars', 'Smart Speakers', 'Same unit', 'Both in W'),
    ('Filter Type', 'Air Purifiers', 'Vacuum Cleaners', 'Shared values', 'HEPA available in both'),
    ('Spin Speed', 'Washing Machines', 'Washer Dryers', 'Same unit', 'Both in rpm'),
    ('Screen Size', 'Televisions', 'Tablets', 'Same unit', 'Both in inch'),
    ('Resolution', 'Televisions', 'Projectors', 'Shared values', 'HD, Full HD, 4K available in both'),
    ('Connectivity', 'Headphones', 'Smart Speakers', 'Shared values', 'Bluetooth available in both'),
    ('Connectivity', 'Tablets', 'Robot Vacuums', 'Shared values', 'Wi-Fi available in both'),
    ('Connectivity', 'Soundbars', 'Projectors', 'Shared values', 'Bluetooth available in both'),
    ('Battery Life', 'Trimmers', 'Robot Vacuums', 'Same unit', 'Both in minutes'),
    ('Battery Life', 'Headphones', 'Electric Toothbrushes', 'Different unit', 'hours against days; do not compare the values'),
    ('Control Type', 'Induction Cooktops', 'Air Fryers', 'Shared values', 'Touch available in both'),
    ('Color', 'Hair Dryers', 'Hair Straighteners', 'Shared values', 'Black, Pink available in both'),
    ('Color', 'Steam Irons', 'Smart Speakers', 'Shared values', 'Blue, White available in both'),
]
