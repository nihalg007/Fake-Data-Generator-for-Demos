"""Strictly synthetic, zero-PII localized datasets for realistic demos.

All email domains use RFC 2606 reserved TLDs (.example / .test) when safe mode
is enabled, and all phone numbers follow fictional/reserved formatting patterns
so no real customer PII can ever appear on screen during a live presentation.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GeoLocation:
    city: str
    state: str
    postal_prefix: str
    postal_digits: int


@dataclass(frozen=True)
class LocaleData:
    code: str
    label: str
    country: str
    currency: str
    currency_symbol: str
    phone_code: str
    first_names: tuple[str, ...]
    last_names: tuple[str, ...]
    companies: tuple[str, ...]
    safe_email_domains: tuple[str, ...]
    demo_email_domains: tuple[str, ...]
    streets: tuple[str, ...]
    locations: tuple[GeoLocation, ...]
    departments: tuple[str, ...]
    job_titles: tuple[str, ...]
    products: tuple[str, ...]
    categories: tuple[str, ...]
    sentences: tuple[str, ...]


LOCALES: dict[str, LocaleData] = {
    "en_IN": LocaleData(
        code="en_IN",
        label="India (en_IN) · INR ₹",
        country="India",
        currency="INR",
        currency_symbol="₹",
        phone_code="+91",
        first_names=(
            "Aarav", "Ananya", "Vihaan", "Diya", "Rohan", "Priya", "Kabir", "Meera",
            "Arjun", "Kavya", "Siddharth", "Neha", "Aditya", "Pooja", "Vikram", "Ishita",
            "Karthik", "Sneha", "Nikhil", "Riya", "Pranav", "Divya", "Harsh", "Tanvi",
            "Dev", "Shreya", "Manish", "Nandini", "Kunal", "Aditi", "Varun", "Aishwarya",
            "Surya", "Bhavna", "Gaurav", "Pallavi", "Yash", "Krithi", "Sameer", "Ritika",
            "Raghav", "Sonia", "Tara", "Akhil", "Deepak", "Meghna", "Nitin", "Swati",
        ),
        last_names=(
            "Sharma", "Patel", "Reddy", "Iyer", "Nair", "Mehta", "Gupta", "Verma",
            "Kulkarni", "Joshi", "Rao", "Singh", "Desai", "Menon", "Chatterjee", "Kapoor",
            "Bhat", "Agarwal", "Malhotra", "Pillai", "Subramanian", "Banerjee", "Shetty", "Chopra",
            "Bose", "Mishra", "Sinha", "Thakur", "Jain", "Pandey", "Tiwari", "Mukherjee",
            "Kaur", "Srinivasan", "Narayanan", "Saxena", "Bansal", "Gowda", "Hegde", "Rathore",
        ),
        companies=(
            "BharatCloud Systems", "DeccanPay Labs", "VayuGrid Analytics", "Sahyadri Retail",
            "IndusStack Tech", "Kaveri Logistics", "LotusFin Digital", "Narmada Health",
            "VedaOps Software", "Konark Mobility", "SuryaCommerce", "Malabar Foods",
            "Triveni Dataworks", "Pragati Robotics", "Satpura Energy", "GangaNet Telecom",
            "Chola Supply Chain", "VidyaSphere EdTech", "Nilgiri Ventures", "Shikhar Security",
        ),
        safe_email_domains=(
            "bharatcloud.example", "deccanpay.example", "vayugrid.test",
            "sahyadri-demo.example", "indusstack.test", "demo.example",
        ),
        demo_email_domains=(
            "bharatcloud.demo", "deccanpay.demo", "vayugrid.demo",
            "sahyadri.demo", "indusstack.demo", "synthmail.test",
        ),
        streets=(
            "MG Road", "Indiranagar 100 Feet Rd", "Ring Road", "Brigade Road",
            "Jubilee Hills Rd", "Banjara Hills Main Rd", "Linking Road", "SG Highway",
            "Anna Salai", "FC Road", "Cyber City Blvd", "Salt Lake Sector V",
            "HSR Layout Sector 2", "Koramangala 80 Feet Rd", "Whitefield Main Rd",
        ),
        locations=(
            GeoLocation("Bengaluru", "Karnataka", "560", 3),
            GeoLocation("Mumbai", "Maharashtra", "400", 3),
            GeoLocation("Pune", "Maharashtra", "411", 3),
            GeoLocation("Hyderabad", "Telangana", "500", 3),
            GeoLocation("Chennai", "Tamil Nadu", "600", 3),
            GeoLocation("Gurugram", "Haryana", "122", 3),
            GeoLocation("Noida", "Uttar Pradesh", "201", 3),
            GeoLocation("Ahmedabad", "Gujarat", "380", 3),
            GeoLocation("Kolkata", "West Bengal", "700", 3),
            GeoLocation("Kochi", "Kerala", "682", 3),
            GeoLocation("Jaipur", "Rajasthan", "302", 3),
            GeoLocation("Coimbatore", "Tamil Nadu", "641", 3),
        ),
        departments=(
            "Engineering", "Product", "Sales", "Customer Success",
            "Finance", "Operations", "Marketing", "People & HR", "Security", "Analytics",
        ),
        job_titles=(
            "Solutions Architect", "Senior Software Engineer", "Product Manager",
            "Account Executive", "Data Analyst", "Revenue Operations Lead",
            "Customer Success Manager", "Engineering Manager", "UX Designer",
            "QA Automation Engineer", "Finance Controller", "Growth Marketer",
        ),
        products=(
            "Astra Pro Wireless Earbuds", "Vayu Smart Air Purifier", "Deccan Mechanical Keyboard",
            "Indus 27-inch 4K Monitor", "Kaveri Travel Backpack 32L", "Lotus Ergonomic Office Chair",
            "Surya Solar Power Bank 20000mAh", "Narmada Insulated Steel Flask", "Triveni USB-C Dock",
            "Shikhar Home Security Camera", "Pragati Noise-Cancel Headset", "Malabar Filter Coffee Maker",
            "Sahyadri Smart Fitness Band", "Nilgiri Bamboo Desk Organizer", "Konark Portable SSD 1TB",
        ),
        categories=(
            "Electronics", "Home & Office", "Accessories", "Audio", "Smart Home", "Workspace", "Lifestyle",
        ),
        sentences=(
            "Express delivery requested before the weekend product showcase.",
            "Priority enterprise account enrolled in quarterly usage reviews.",
            "GST-compliant invoice generated automatically after dispatch.",
            "Customer opted in for proactive WhatsApp shipment tracking updates.",
            "Verified synthetic record created for interactive sales walkthrough.",
            "Automated retry scheduled following a transient gateway timeout.",
        ),
    ),
    "en_US": LocaleData(
        code="en_US",
        label="United States (en_US) · USD $",
        country="United States",
        currency="USD",
        currency_symbol="$",
        phone_code="+1",
        first_names=(
            "Liam", "Olivia", "Noah", "Emma", "Ethan", "Ava", "Lucas", "Sophia",
            "Mason", "Mia", "Logan", "Charlotte", "Jackson", "Amelia", "Aiden", "Harper",
            "Caleb", "Evelyn", "Owen", "Abigail", "Nathan", "Chloe", "Ryan", "Hannah",
            "Dylan", "Grace", "Hannah", "Zoe", "Gabriel", "Lily", "Samuel", "Nora",
        ),
        last_names=(
            "Miller", "Davis", "Wilson", "Anderson", "Taylor", "Thomas", "Moore", "Jackson",
            "Martin", "Thompson", "White", "Harris", "Clark", "Lewis", "Walker", "Hall",
            "Young", "Allen", "King", "Wright", "Scott", "Green", "Baker", "Adams",
            "Nelson", "Carter", "Mitchell", "Roberts", "Turner", "Phillips", "Campbell", "Parker",
        ),
        companies=(
            "Northstar Cloud", "Redwood Metrics", "HarborPay Corp", "Sierra Logic",
            "Cascade Commerce", "SummitGrid AI", "BluePine Health", "BeaconOps",
            "Keystone Freight", "SilverLake Data", "Canyon Security", "Oakridge Retail",
        ),
        safe_email_domains=(
            "northstar.example", "redwood.example", "harborpay.test",
            "sierralogic.example", "cascade.test", "demo.example",
        ),
        demo_email_domains=(
            "northstar.demo", "redwood.demo", "harborpay.demo",
            "sierralogic.demo", "cascade.demo", "synthmail.test",
        ),
        streets=(
            "Market Street", "Oak Avenue", "Congress Ave", "Peachtree Rd",
            "Mission Blvd", "Cedar Lane", "Madison Ave", "Lakeshore Drive",
            "Pine Street", "Harbor View Way", "Broadway", "University Ave",
        ),
        locations=(
            GeoLocation("San Francisco", "California", "941", 2),
            GeoLocation("Seattle", "Washington", "981", 2),
            GeoLocation("Austin", "Texas", "787", 2),
            GeoLocation("New York", "New York", "100", 2),
            GeoLocation("Chicago", "Illinois", "606", 2),
            GeoLocation("Boston", "Massachusetts", "021", 2),
            GeoLocation("Denver", "Colorado", "802", 2),
            GeoLocation("Atlanta", "Georgia", "303", 2),
            GeoLocation("Portland", "Oregon", "972", 2),
            GeoLocation("Miami", "Florida", "331", 2),
        ),
        departments=(
            "Engineering", "Product", "Sales", "Customer Success",
            "Finance", "Operations", "Marketing", "People Ops", "Security", "Data Science",
        ),
        job_titles=(
            "Staff Software Engineer", "Product Manager", "Account Executive",
            "Solutions Consultant", "Analytics Engineer", "Customer Success Manager",
            "DevOps Lead", "VP of Sales", "UX Researcher", "Finance Manager",
        ),
        products=(
            "Northstar ANC Studio Headphones", "Redwood Ergonomic Standing Desk",
            "Cascade 34-inch Ultrawide Display", "Summit Mechanical Keyboard Pro",
            "Harbor ThunderDock USB4", "BluePine Smart Air Monitor",
            "Beacon Portable NVMe 2TB", "Keystone Commuter Backpack",
            "SilverLake Webcam 4K HDR", "Oakridge Ceramic Mug Warmer",
        ),
        categories=(
            "Electronics", "Workspace", "Audio", "Accessories", "Smart Office", "Storage", "Lifestyle",
        ),
        sentences=(
            "Annual renewal opportunity flagged for executive business review.",
            "Standard two-day ground shipping confirmed via fulfillment center.",
            "Automated usage alert triggered above 85 percent seat utilization.",
            "Synthetic demo record prepared for quarterly board presentation.",
            "Self-serve workspace upgraded seamlessly to Enterprise tier.",
        ),
    ),
    "en_GB": LocaleData(
        code="en_GB",
        label="United Kingdom (en_GB) · GBP £",
        country="United Kingdom",
        currency="GBP",
        currency_symbol="£",
        phone_code="+44",
        first_names=(
            "Oliver", "George", "Harry", "Arthur", "Leo", "Amelia", "Isla", "Ava",
            "Freya", "Florence", "Theo", "Oscar", "Charlie", "Poppy", "Grace", "Ella",
            "Henry", "Alfie", "Evie", "Sienna", "Edward", "Maya", "Jack", "Rosie",
        ),
        last_names=(
            "Smith", "Jones", "Taylor", "Brown", "Williams", "Davies", "Evans", "Roberts",
            "Hughes", "Edwards", "Green", "Hall", "Wood", "Clarke", "Patel", "Khan",
            "Turner", "Cooper", "Ward", "Bennett", "Bennett", "Shaw", "Morgan", "Hughes",
        ),
        companies=(
            "ThamesCloud Ltd", "AlbionPay", "Cotswold Retail Group", "Highland Metrics",
            "Severn Logistics", "Mersey Digital", "CamBridge Labs", "CrownGrid Systems",
        ),
        safe_email_domains=(
            "thamescloud.example", "albionpay.example", "cotswold.test", "demo.example",
        ),
        demo_email_domains=(
            "thamescloud.demo", "albionpay.demo", "cotswold.demo", "synthmail.test",
        ),
        streets=(
            "High Street", "Queen Victoria Street", "Station Road", "Park Lane",
            "King's Road", "Church Lane", "Mill Road", "Victoria Avenue",
        ),
        locations=(
            GeoLocation("London", "Greater London", "EC1A ", 1),
            GeoLocation("Manchester", "Greater Manchester", "M1 ", 1),
            GeoLocation("Edinburgh", "Scotland", "EH1 ", 1),
            GeoLocation("Bristol", "South West", "BS1 ", 1),
            GeoLocation("Birmingham", "West Midlands", "B1 ", 1),
            GeoLocation("Leeds", "Yorkshire", "LS1 ", 1),
            GeoLocation("Cambridge", "East of England", "CB1 ", 1),
            GeoLocation("Glasgow", "Scotland", "G1 ", 1),
        ),
        departments=(
            "Engineering", "Commercial", "Product", "Finance", "Operations", "Customer Care", "Marketing",
        ),
        job_titles=(
            "Principal Engineer", "Account Director", "Product Owner", "BI Analyst",
            "Delivery Manager", "Operations Lead", "Design Lead", "Commercial Analyst",
        ),
        products=(
            "Thames Wireless Dock", "Albion Travel Adapter Pro", "Cotswold Merino Desk Mat",
            "Highland Studio Microphone", "Severn Dual Monitor Arm", "CrownGrid Smart Plug Pack",
        ),
        categories=("Electronics", "Workspace", "Accessories", "Audio", "Travel", "Smart Home"),
        sentences=(
            "VAT invoice dispatched to the accounts payable contact.",
            "Next-day courier collection scheduled from regional depot.",
            "Demo cohort configured for live product walkthrough.",
            "Customer feedback score recorded after onboarding milestone.",
        ),
    ),
    "de_DE": LocaleData(
        code="de_DE",
        label="Germany (de_DE) · EUR €",
        country="Germany",
        currency="EUR",
        currency_symbol="€",
        phone_code="+49",
        first_names=(
            "Lukas", "Leon", "Finn", "Jonas", "Noah", "Paul", "Mia", "Emma",
            "Hannah", "Sofia", "Lina", "Emilia", "Felix", "Maximilian", "Clara", "Marie",
            "Ben", "Elias", "Lena", "Anna", "Tim", "Julian", "Lea", "Laura",
        ),
        last_names=(
            "Müller", "Schmidt", "Schneider", "Fischer", "Weber", "Meyer", "Wagner", "Becker",
            "Schulz", "Hoffmann", "Schäfer", "Koch", "Bauer", "Richter", "Klein", "Wolf",
            "Neumann", "Schwarz", "Zimmermann", "Braun", "Krüger", "Hofmann", "Hartmann", "Lange",
        ),
        companies=(
            "RheinCloud GmbH", "AlpenPay AG", "HanseLogistik", "IsarWerk Systems",
            "SpreeData Labs", "Schwarzwald Tech", "Nordlicht Analytics", "Taunus Digital",
        ),
        safe_email_domains=(
            "rheincloud.example", "alpenpay.example", "hanselogistik.test", "demo.example",
        ),
        demo_email_domains=(
            "rheincloud.demo", "alpenpay.demo", "hanselogistik.demo", "synthmail.test",
        ),
        streets=(
            "Hauptstraße", "Friedrichstraße", "Bahnhofstraße", "Berliner Allee",
            "Goethestraße", "Schillerstraße", "Königsallee", "Industriestraße",
        ),
        locations=(
            GeoLocation("Berlin", "Berlin", "10", 3),
            GeoLocation("Munich", "Bayern", "80", 3),
            GeoLocation("Hamburg", "Hamburg", "20", 3),
            GeoLocation("Frankfurt", "Hessen", "60", 3),
            GeoLocation("Stuttgart", "Baden-Württemberg", "70", 3),
            GeoLocation("Cologne", "Nordrhein-Westfalen", "50", 3),
            GeoLocation("Düsseldorf", "Nordrhein-Westfalen", "40", 3),
            GeoLocation("Leipzig", "Sachsen", "04", 3),
        ),
        departments=(
            "Entwicklung", "Vertrieb", "Produkt", "Finanzen", "Betrieb", "Marketing", "Personal",
        ),
        job_titles=(
            "Softwareentwickler", "Produktmanager", "Vertriebsleiter", "Datenanalyst",
            "Projektmanager", "Kundenbetreuer", "Systemarchitekt", "UX-Designer",
        ),
        products=(
            "RheinCloud Docking Station", "Alpen Audio Studio Kit", "IsarWerk Mechanische Tastatur",
            "Hanse 4K Monitor Pro", "SpreeData Portable SSD", "Nordlicht Smart Lampe",
        ),
        categories=("Elektronik", "Büro", "Audio", "Zubehör", "Speicher", "Smart Home"),
        sentences=(
            "Synthetischer Demodatensatz für die Live-Präsentation erstellt.",
            "Liefertermin bestätigt über das regionale Logistikzentrum.",
            "Automatische Rechnungserstellung erfolgreich abgeschlossen.",
        ),
    ),
    "ja_JP": LocaleData(
        code="ja_JP",
        label="Japan (ja_JP) · JPY ¥",
        country="Japan",
        currency="JPY",
        currency_symbol="¥",
        phone_code="+81",
        first_names=(
            "Haruto", "Sota", "Yuto", "Ren", "Itsuki", "Hina", "Yui", "Aoi",
            "Sakura", "Mio", "Kaito", "Riku", "Asahi", "Akari", "Mei", "Yuna",
            "Takumi", "Kenji", "Hana", "Nanami", "Sora", "Daiki", "Kana", "Emi",
        ),
        last_names=(
            "Sato", "Suzuki", "Takahashi", "Tanaka", "Watanabe", "Ito", "Yamamoto", "Nakamura",
            "Kobayashi", "Kato", "Yoshida", "Yamada", "Sasaki", "Yamaguchi", "Matsumoto", "Inoue",
            "Kimura", "Hayashi", "Shimizu", "Mori", "Abe", "Ikeda", "Hashimoto", "Ishikawa",
        ),
        companies=(
            "Shibuya Cloud KK", "Kansai Pay Systems", "Hakone Logistics", "FujiData Labs",
            "SakuraNet Digital", "Koto Mobility", "NihonGrid Tech", "Odaiba Robotics",
        ),
        safe_email_domains=(
            "shibuyacloud.example", "kansaipay.example", "fujidata.test", "demo.example",
        ),
        demo_email_domains=(
            "shibuyacloud.demo", "kansaipay.demo", "fujidata.demo", "synthmail.test",
        ),
        streets=(
            "Chuo-dori", "Omotesando", "Midosuji Blvd", "Shijo Street",
            "Ginza Line Ave", "Roppongi Hills Way", "Sakae Street", "Marunouchi",
        ),
        locations=(
            GeoLocation("Tokyo", "Tokyo", "100-00", 2),
            GeoLocation("Osaka", "Osaka", "530-00", 2),
            GeoLocation("Yokohama", "Kanagawa", "220-00", 2),
            GeoLocation("Nagoya", "Aichi", "450-00", 2),
            GeoLocation("Fukuoka", "Fukuoka", "810-00", 2),
            GeoLocation("Kyoto", "Kyoto", "600-80", 2),
            GeoLocation("Sapporo", "Hokkaido", "060-00", 2),
            GeoLocation("Kobe", "Hyogo", "650-00", 2),
        ),
        departments=(
            "Engineering", "Product", "Sales", "Operations", "Finance", "Design", "Support",
        ),
        job_titles=(
            "Backend Engineer", "Product Manager", "Enterprise Sales", "Data Scientist",
            "Operations Specialist", "Customer Engineer", "UI Designer", "QA Lead",
        ),
        products=(
            "Fuji Compact Keyboard", "Sakura Quiet Mouse", "Koto 4K Portable Display",
            "Shibuya USB-C Hub Pro", "Hakone Travel Sleeve", "Odaiba Smart Desk Lamp",
        ),
        categories=("Electronics", "Workspace", "Accessories", "Audio", "Mobile", "Lifestyle"),
        sentences=(
            "Scheduled priority dispatch from the Tokyo fulfillment hub.",
            "Synthetic enterprise account seeded for interactive product demo.",
            "Quarterly renewal summary ready for live stakeholder walkthrough.",
        ),
    ),
}
