"""Merchant catalogue used to generate synthetic statements and to train the categoriser.

Each category maps to a list of (merchant name, typical amount range in INR).
Names are deliberately written the way they show up on Indian bank statements.
"""

CATEGORIES = [
    "Food & Dining",
    "Groceries",
    "Travel",
    "Shopping",
    "Subscriptions",
    "Bills & Utilities",
    "Entertainment",
    "Health",
    "Rent",
    "Transfers",
]

MERCHANTS = {
    "Food & Dining": [
        ("ZOMATO", (150, 900)), ("SWIGGY", (150, 850)), ("DOMINOS PIZZA", (250, 900)),
        ("MCDONALDS", (150, 600)), ("KFC", (200, 700)), ("STARBUCKS", (250, 700)),
        ("CHAAYOS", (120, 400)), ("BURGER KING", (180, 600)), ("HALDIRAMS", (150, 700)),
        ("BEHROUZ BIRYANI", (300, 900)), ("FAASOS", (200, 600)), ("CAFE COFFEE DAY", (150, 500)),
        ("BARBEQUE NATION", (900, 3000)), ("PIZZA HUT", (300, 1000)), ("EATSURE", (200, 700)),
        ("THIRD WAVE COFFEE", (200, 600)), ("WOW MOMO", (150, 450)), ("SUBWAY", (200, 500)),
        ("BIKANERVALA", (200, 800)), ("SOCIAL RESTAURANT", (800, 2500)),
    ],
    "Groceries": [
        ("BIGBASKET", (400, 3000)), ("BLINKIT", (150, 1500)), ("ZEPTO", (150, 1500)),
        ("DMART", (800, 4000)), ("RELIANCE FRESH", (300, 2000)), ("JIOMART", (300, 2500)),
        ("SWIGGY INSTAMART", (150, 1500)), ("MORE SUPERMARKET", (300, 2000)),
        ("SPENCERS RETAIL", (300, 2500)), ("NATURES BASKET", (500, 3000)),
        ("STAR BAZAAR", (500, 3500)), ("COUNTRY DELIGHT", (300, 1200)),
        ("BB DAILY", (200, 900)), ("LOCAL KIRANA STORE", (100, 800)),
    ],
    "Travel": [
        ("UBER", (120, 700)), ("OLA CABS", (120, 650)), ("RAPIDO", (40, 250)),
        ("IRCTC", (400, 3500)), ("MAKEMYTRIP", (2500, 15000)), ("INDIGO AIRLINES", (3000, 12000)),
        ("GOIBIBO", (2000, 12000)), ("REDBUS", (500, 2500)), ("CLEARTRIP", (2500, 14000)),
        ("AIR INDIA", (3500, 15000)), ("INDIAN OIL PETROL", (500, 3000)),
        ("HP PETROL PUMP", (500, 3000)), ("FASTAG RECHARGE", (200, 1000)),
        ("NAMMA METRO", (50, 500)), ("DELHI METRO RAIL", (50, 500)), ("YATRA", (2000, 10000)),
    ],
    "Shopping": [
        ("AMAZON", (300, 5000)), ("FLIPKART", (300, 6000)), ("MYNTRA", (600, 4000)),
        ("AJIO", (600, 3500)), ("NYKAA", (400, 2500)), ("MEESHO", (200, 1500)),
        ("DECATHLON", (500, 5000)), ("CROMA", (1000, 25000)), ("RELIANCE DIGITAL", (1000, 20000)),
        ("H AND M", (800, 4000)), ("ZARA", (1500, 6000)), ("LIFESTYLE STORES", (800, 4500)),
        ("WESTSIDE", (700, 3500)), ("IKEA", (1000, 12000)), ("TATA CLIQ", (800, 8000)),
        ("FIRSTCRY", (400, 2500)), ("LENSKART", (1000, 5000)), ("URBANIC", (500, 2500)),
    ],
    "Subscriptions": [
        ("NETFLIX", (199, 649)), ("SPOTIFY", (119, 179)), ("AMAZON PRIME", (299, 1499)),
        ("DISNEY HOTSTAR", (299, 899)), ("YOUTUBE PREMIUM", (129, 189)), ("APPLE ICLOUD", (75, 219)),
        ("GOOGLE ONE", (130, 650)), ("SONYLIV", (299, 999)), ("ZEE5", (99, 599)),
        ("LINKEDIN PREMIUM", (1500, 2500)), ("CULT FIT", (999, 2499)), ("JIOCINEMA PREMIUM", (29, 89)),
        ("MICROSOFT 365", (489, 699)), ("NOTION LABS", (330, 830)), ("COURSERA", (2000, 4000)),
    ],
    "Bills & Utilities": [
        ("AIRTEL POSTPAID", (499, 1200)), ("JIO PREPAID RECHARGE", (239, 999)),
        ("BESCOM ELECTRICITY", (600, 3000)), ("TATA POWER", (700, 3200)), ("ACT FIBERNET", (700, 1500)),
        ("VI POSTPAID", (399, 999)), ("MAHANAGAR GAS", (300, 1200)), ("BWSSB WATER", (200, 800)),
        ("HATHWAY BROADBAND", (600, 1200)), ("TATA PLAY DTH", (300, 700)), ("BSNL", (300, 800)),
        ("ADANI ELECTRICITY", (700, 3500)), ("INDANE GAS", (850, 1100)), ("LIC PREMIUM", (2000, 6000)),
    ],
    "Entertainment": [
        ("BOOKMYSHOW", (300, 1500)), ("PVR CINEMAS", (300, 1400)), ("INOX MOVIES", (300, 1300)),
        ("STEAM GAMES", (200, 3000)), ("PLAYSTATION STORE", (500, 4000)), ("DISTRICT BY ZOMATO", (400, 3000)),
        ("SMAAASH", (500, 2000)), ("WONDERLA", (1200, 4000)), ("TIMEZONE", (300, 1500)),
        ("PAYTM INSIDER", (500, 3500)), ("CINEPOLIS", (300, 1200)), ("DREAM11", (100, 1000)),
    ],
    "Health": [
        ("APOLLO PHARMACY", (150, 2000)), ("PHARMEASY", (200, 2500)), ("NETMEDS", (200, 2000)),
        ("1MG TATA", (200, 2000)), ("PRACTO", (300, 1500)), ("MEDPLUS", (150, 1500)),
        ("APOLLO HOSPITALS", (800, 8000)), ("FORTIS HEALTHCARE", (1000, 9000)),
        ("THYROCARE", (500, 3000)), ("DR LAL PATHLABS", (500, 3500)), ("MANIPAL HOSPITAL", (800, 8000)),
        ("WELLNESS FOREVER", (150, 1500)),
    ],
    "Rent": [
        ("NOBROKER RENT", (15000, 30000)), ("HOUSING RENT PAY", (15000, 30000)),
        ("CRED RENTPAY", (15000, 30000)), ("RENT TO LANDLORD", (12000, 28000)),
        ("NESTAWAY", (10000, 22000)), ("SOCIETY MAINTENANCE", (1500, 4000)),
        ("STANZA LIVING", (9000, 18000)), ("ZOLO STAYS", (8000, 16000)),
    ],
    "Transfers": [
        ("ATM CASH WITHDRAWAL", (500, 10000)), ("SELF TRANSFER", (1000, 20000)),
        ("CREDIT CARD BILL PAYMENT", (2000, 30000)), ("ZERODHA BROKING", (1000, 15000)),
        ("GROWW MUTUAL FUND", (500, 10000)), ("SIP HDFC MF", (1000, 5000)),
        ("PPF DEPOSIT", (1000, 10000)), ("SENT TO FRIEND", (200, 5000)),
        ("SPLITWISE SETTLE", (200, 3000)), ("RD INSTALMENT", (1000, 5000)),
    ],
}

# Prefix/suffix noise seen on real statements.
BANKS = ["HDFC", "ICIC", "SBIN", "AXIS", "KKBK", "YESB", "PYTM", "UTIB"]
CITIES = ["BANGALORE", "MUMBAI", "DELHI", "PUNE", "HYDERABAD", "CHENNAI", "KOLKATA", "BHUBANESWAR"]
TEMPLATES = [
    "UPI/{ref}/{m}/{bank}/Payment",
    "UPI-{m}-{handle}@{psp}-{bank}0001234-{ref}",
    "POS {ref6} {m} {city}",
    "{m}*{suffix} {city}",
    "ACH D- {m}-{ref6}",
    "NEFT DR-{bank}0000123-{m}-{ref}",
    "IMPS/{ref}/{m}",
    "{m} {city} IN",
    "BIL/ONL/{ref6}/{m}",
]
PSPS = ["ybl", "okaxis", "paytm", "okhdfcbank", "oksbi", "ibl", "axl"]
SUFFIXES = ["ORDER", "ONLINE", "PVT LTD", "INDIA", "LTD", "PAYMENTS", "STORE", "APP"]
