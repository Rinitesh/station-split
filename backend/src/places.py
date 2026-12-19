"""
Cities, railway stations and drop areas.

Station names follow Indian Railways' official names and are shown as "Name (CODE)".
Coordinates are approximate (good to roughly half a kilometre), which is enough for
grouping people whose drop areas are within a few kilometres of each other.

Each area id is prefixed with its city ("delhi:cp"), so area ids are unique across cities.
"""

EXIT = "Main exit, outside the station building"

# city id: (city name, state, {code: (station name, lat, lon, pickup point)}, {area id: (name, lat, lon)})
CITIES = {
    "delhi": ("Delhi NCR", "Delhi", {
        "NDLS": ("New Delhi", 28.6430, 77.2194, "Ajmeri Gate side, main exit"),
        "DLI": ("Delhi Junction", 28.6612, 77.2276, EXIT),
        "NZM": ("Hazrat Nizamuddin", 28.5880, 77.2530, "Main entrance, outside Platform 1"),
        "ANVT": ("Anand Vihar Terminal", 28.6505, 77.3150, EXIT),
        "DEE": ("Delhi Sarai Rohilla", 28.6630, 77.1870, EXIT),
        "GZB": ("Ghaziabad Junction", 28.6500, 77.4260, EXIT),
        "GGN": ("Gurugram", 28.4870, 77.0170, EXIT),
        "FDB": ("Faridabad", 28.4100, 77.3100, EXIT),
    }, {
        "cp": ("Connaught Place", 28.6315, 77.2167),
        "karolbagh": ("Karol Bagh", 28.6519, 77.1909),
        "northcampus": ("DU North Campus", 28.6880, 77.2100),
        "rohini": ("Rohini", 28.7383, 77.0822),
        "pitampura": ("Pitampura", 28.6990, 77.1380),
        "laxminagar": ("Laxmi Nagar", 28.6304, 77.2777),
        "mayurvihar": ("Mayur Vihar", 28.6077, 77.2940),
        "lajpat": ("Lajpat Nagar", 28.5677, 77.2433),
        "saket": ("Saket", 28.5245, 77.2066),
        "hauzkhas": ("Hauz Khas / IIT Delhi", 28.5450, 77.1926),
        "vasantkunj": ("Vasant Kunj", 28.5200, 77.1580),
        "dwarka": ("Dwarka", 28.5921, 77.0460),
        "janakpuri": ("Janakpuri", 28.6219, 77.0878),
        "noida18": ("Noida Sector 18", 28.5708, 77.3260),
        "noida62": ("Noida Sector 62", 28.6270, 77.3727),
        "indirapuram": ("Indirapuram", 28.6460, 77.3690),
        "ghaziabad": ("Ghaziabad (Raj Nagar)", 28.6692, 77.4538),
        "kavinagar": ("Ghaziabad (Kavi Nagar)", 28.6700, 77.4400),
        "cybercity": ("Gurugram Cyber City", 28.4950, 77.0890),
        "gurgaon29": ("Gurugram Sector 29", 28.4683, 77.0640),
        "faridabad": ("Faridabad (NIT)", 28.3900, 77.3000),
        "faridabad15": ("Faridabad Sector 15", 28.3960, 77.3180),
    }),
    "lucknow": ("Lucknow", "Uttar Pradesh", {
        "LKO": ("Lucknow Charbagh", 26.8317, 80.9196, EXIT),
        "LJN": ("Lucknow Junction", 26.8300, 80.9230, EXIT),
        "GTNR": ("Gomti Nagar", 26.8590, 81.0130, EXIT),
    }, {
        "hazratganj": ("Hazratganj", 26.8500, 80.9460),
        "aminabad": ("Aminabad", 26.8460, 80.9250),
        "lkouniv": ("Lucknow University", 26.8655, 80.9378),
        "aliganj": ("Aliganj", 26.8925, 80.9420),
        "gomtinagar": ("Gomti Nagar", 26.8560, 81.0080),
        "indiranagar": ("Indira Nagar", 26.8840, 80.9990),
        "alambagh": ("Alambagh", 26.8130, 80.9030),
    }),
    "kanpur": ("Kanpur", "Uttar Pradesh", {
        "CNB": ("Kanpur Central", 26.4537, 80.3510, EXIT),
    }, {
        "civillines": ("Civil Lines", 26.4720, 80.3500),
        "swaroopnagar": ("Swaroop Nagar", 26.4835, 80.3157),
        "kakadeo": ("Kakadeo", 26.4800, 80.2960),
        "kidwainagar": ("Kidwai Nagar", 26.4300, 80.3190),
        "govindnagar": ("Govind Nagar", 26.4380, 80.3000),
        "iitk": ("IIT Kanpur", 26.5123, 80.2329),
    }),
    "prayagraj": ("Prayagraj", "Uttar Pradesh", {
        "PRYJ": ("Prayagraj Junction", 25.4470, 81.8300, EXIT),
    }, {
        "civillines": ("Civil Lines", 25.4530, 81.8350),
        "katra": ("Katra", 25.4600, 81.8500),
        "univ": ("University of Allahabad", 25.4620, 81.8600),
        "teliyarganj": ("Teliyarganj / MNNIT", 25.4920, 81.8640),
        "naini": ("Naini", 25.3950, 81.8700),
        "jhunsi": ("Jhunsi", 25.4300, 81.9100),
    }),
    "varanasi": ("Varanasi", "Uttar Pradesh", {
        "BSB": ("Varanasi Junction", 25.3264, 82.9870, EXIT),
        "BSBS": ("Banaras", 25.2930, 82.9670, EXIT),
    }, {
        "cantt": ("Cantonment", 25.3390, 82.9750),
        "sigra": ("Sigra", 25.3200, 82.9900),
        "godowlia": ("Godowlia / Dashashwamedh", 25.3090, 83.0100),
        "bhelupur": ("Bhelupur", 25.2950, 83.0000),
        "bhu": ("BHU / Lanka", 25.2677, 82.9913),
        "sarnath": ("Sarnath", 25.3800, 83.0230),
    }),
    "gorakhpur": ("Gorakhpur", "Uttar Pradesh", {
        "GKP": ("Gorakhpur Junction", 26.7590, 83.3820, EXIT),
    }, {
        "golghar": ("Golghar", 26.7620, 83.3700),
        "gorakhnath": ("Gorakhnath Temple", 26.7790, 83.3570),
        "ddu": ("DDU Gorakhpur University", 26.7470, 83.3800),
        "taramandal": ("Taramandal", 26.7350, 83.3950),
        "raptinagar": ("Rapti Nagar", 26.7880, 83.3980),
        "brd": ("BRD Medical College", 26.8040, 83.4010),
    }),
    "agra": ("Agra", "Uttar Pradesh", {
        "AGC": ("Agra Cantt", 27.1580, 77.9900, EXIT),
        "AF": ("Agra Fort", 27.1820, 78.0180, EXIT),
    }, {
        "sadar": ("Sadar Bazaar", 27.1600, 78.0050),
        "tajganj": ("Taj Ganj", 27.1650, 78.0410),
        "sanjayplace": ("Sanjay Place", 27.2000, 78.0050),
        "kamlanagar": ("Kamla Nagar", 27.2200, 78.0200),
        "dayalbagh": ("Dayalbagh", 27.2240, 78.0130),
        "sikandra": ("Sikandra", 27.2200, 77.9500),
    }),
    "meerut": ("Meerut", "Uttar Pradesh", {
        "MTC": ("Meerut City", 28.9927, 77.7076, EXIT),
    }, {
        "begumbridge": ("Begum Bridge", 28.9900, 77.7150),
        "shastrinagar": ("Shastri Nagar", 28.9620, 77.7270),
        "cantt": ("Meerut Cantt", 29.0050, 77.7000),
        "ccsu": ("CCS University", 28.9690, 77.7400),
        "pallavpuram": ("Pallavpuram", 29.0390, 77.7020),
    }),
    "bareilly": ("Bareilly", "Uttar Pradesh", {
        "BE": ("Bareilly Junction", 28.3555, 79.4140, EXIT),
    }, {
        "civillines": ("Civil Lines", 28.3600, 79.4250),
        "rajendranagar": ("Rajendra Nagar", 28.3800, 79.4250),
        "cantt": ("Bareilly Cantt", 28.3500, 79.4500),
        "izatnagar": ("Izatnagar / IVRI", 28.3700, 79.4150),
        "kutubkhana": ("Kutubkhana", 28.3670, 79.4300),
    }),
    "jhansi": ("Jhansi", "Uttar Pradesh", {
        "VGLJ": ("Virangana Lakshmibai Jhansi Junction", 25.4425, 78.5640, EXIT),
    }, {
        "sipri": ("Sipri Bazaar", 25.4500, 78.5500),
        "fort": ("Jhansi Fort area", 25.4580, 78.5750),
        "civillines": ("Civil Lines", 25.4500, 78.5800),
        "bu": ("Bundelkhand University", 25.4800, 78.6000),
        "medical": ("Medical College", 25.4300, 78.5800),
    }),
    "patna": ("Patna", "Bihar", {
        "PNBE": ("Patna Junction", 25.6030, 85.1370, EXIT),
        "RJPB": ("Rajendra Nagar Terminal", 25.6020, 85.1600, EXIT),
        "PPTA": ("Patliputra Junction", 25.6230, 85.0870, EXIT),
    }, {
        "gandhimaidan": ("Gandhi Maidan", 25.6170, 85.1440),
        "boringroad": ("Boring Road", 25.6140, 85.1110),
        "kankarbagh": ("Kankarbagh", 25.5950, 85.1600),
        "rajendranagar": ("Rajendra Nagar", 25.6050, 85.1650),
        "patliputra": ("Patliputra Colony", 25.6200, 85.0960),
        "danapur": ("Danapur", 25.6260, 85.0480),
    }),
    "jaipur": ("Jaipur", "Rajasthan", {
        "JP": ("Jaipur Junction", 26.9196, 75.7878, EXIT),
        "GADJ": ("Gandhinagar Jaipur", 26.8870, 75.8000, EXIT),
    }, {
        "miroad": ("MI Road", 26.9150, 75.8050),
        "cscheme": ("C-Scheme", 26.9050, 75.8000),
        "rajapark": ("Raja Park", 26.8950, 75.8300),
        "malviyanagar": ("Malviya Nagar / MNIT", 26.8570, 75.8150),
        "vaishali": ("Vaishali Nagar", 26.9120, 75.7430),
        "mansarovar": ("Mansarovar", 26.8700, 75.7600),
        "jagatpura": ("Jagatpura", 26.8200, 75.8600),
    }),
    "chandigarh": ("Chandigarh Tricity", "Chandigarh", {
        "CDG": ("Chandigarh Junction", 30.7020, 76.8220, EXIT),
    }, {
        "sec17": ("Sector 17", 30.7410, 76.7830),
        "sec22": ("Sector 22", 30.7330, 76.7740),
        "sec35": ("Sector 35", 30.7230, 76.7590),
        "pu": ("Panjab University", 30.7600, 76.7680),
        "panchkula": ("Panchkula Sector 5", 30.6960, 76.8530),
        "mohali": ("Mohali Phase 7", 30.7050, 76.7200),
        "zirakpur": ("Zirakpur", 30.6420, 76.8170),
    }),
    "amritsar": ("Amritsar", "Punjab", {
        "ASR": ("Amritsar Junction", 31.6330, 74.8670, EXIT),
    }, {
        "goldentemple": ("Golden Temple area", 31.6200, 74.8765),
        "hallbazaar": ("Hall Bazaar", 31.6290, 74.8740),
        "ranjitavenue": ("Ranjit Avenue", 31.6550, 74.8580),
        "cantt": ("Amritsar Cantt", 31.6550, 74.8450),
        "gndu": ("Guru Nanak Dev University", 31.6340, 74.8250),
    }),
    "ludhiana": ("Ludhiana", "Punjab", {
        "LDH": ("Ludhiana Junction", 30.9120, 75.8490, EXIT),
    }, {
        "ghantaghar": ("Ghanta Ghar", 30.9110, 75.8530),
        "sarabhanagar": ("Sarabha Nagar", 30.8890, 75.8210),
        "modeltown": ("Model Town", 30.8920, 75.8520),
        "pau": ("Punjab Agricultural University", 30.9020, 75.8060),
        "dugri": ("Dugri", 30.8650, 75.8420),
    }),
    "jalandhar": ("Jalandhar", "Punjab", {
        "JUC": ("Jalandhar City", 31.3328, 75.5832, EXIT),
    }, {
        "modeltown": ("Model Town", 31.3050, 75.5800),
        "ramamandi": ("Rama Mandi", 31.3160, 75.6150),
        "cantt": ("Jalandhar Cantt", 31.2910, 75.6460),
        "lajpatnagar": ("Lajpat Nagar", 31.3200, 75.5800),
        "bastisheikh": ("Basti Sheikh", 31.3290, 75.5560),
    }),
    "ambala": ("Ambala", "Haryana", {
        "UMB": ("Ambala Cantt Junction", 30.3368, 76.8386, EXIT),
    }, {
        "sadar": ("Sadar Bazaar", 30.3420, 76.8460),
        "ambalacity": ("Ambala City", 30.3780, 76.7780),
        "maheshnagar": ("Mahesh Nagar", 30.3250, 76.8200),
        "baldevnagar": ("Baldev Nagar", 30.3600, 76.8000),
        "cantt": ("Ambala Cantt", 30.3500, 76.8500),
    }),
    "dehradun": ("Dehradun", "Uttarakhand", {
        "DDN": ("Dehradun", 30.3165, 78.0322, EXIT),
    }, {
        "clocktower": ("Clock Tower", 30.3243, 78.0410),
        "rajpurroad": ("Rajpur Road", 30.3420, 78.0600),
        "isbt": ("ISBT", 30.2880, 77.9980),
        "premnagar": ("Prem Nagar", 30.3350, 77.9550),
        "clementtown": ("Clement Town", 30.2690, 78.0080),
        "sahastradhara": ("Sahastradhara Road / IT Park", 30.3600, 78.0850),
    }),
    "jammu": ("Jammu", "Jammu and Kashmir", {
        "JAT": ("Jammu Tawi", 32.7066, 74.8790, EXIT),
    }, {
        "gandhinagar": ("Gandhi Nagar", 32.7100, 74.8600),
        "raghunath": ("Raghunath Bazaar", 32.7300, 74.8650),
        "trikutanagar": ("Trikuta Nagar", 32.6950, 74.8700),
        "bahuplaza": ("Bahu Plaza", 32.7050, 74.8740),
        "canalroad": ("Canal Road", 32.7350, 74.8560),
    }),
    "gwalior": ("Gwalior", "Madhya Pradesh", {
        "GWL": ("Gwalior Junction", 26.2167, 78.1825, EXIT),
    }, {
        "lashkar": ("Lashkar (Maharaj Bada)", 26.1980, 78.1550),
        "citycentre": ("City Centre", 26.2120, 78.1950),
        "thatipur": ("Thatipur", 26.2200, 78.2100),
        "morar": ("Morar", 26.2280, 78.2250),
        "phoolbagh": ("Phool Bagh", 26.2100, 78.1700),
    }),
    "bhopal": ("Bhopal", "Madhya Pradesh", {
        "BPL": ("Bhopal Junction", 23.2681, 77.4130, EXIT),
        "RKMP": ("Rani Kamlapati", 23.2290, 77.4380, EXIT),
    }, {
        "mpnagar": ("MP Nagar", 23.2330, 77.4340),
        "newmarket": ("New Market / TT Nagar", 23.2330, 77.4000),
        "arera": ("Arera Colony", 23.2120, 77.4330),
        "kolar": ("Kolar Road", 23.1800, 77.4200),
        "lalghati": ("Lalghati", 23.2840, 77.3700),
        "manit": ("MANIT", 23.2160, 77.4070),
    }),
    "mumbai": ("Mumbai", "Maharashtra", {
        "CSMT": ("Chhatrapati Shivaji Maharaj Terminus", 18.9398, 72.8355, EXIT),
        "MMCT": ("Mumbai Central", 18.9690, 72.8205, EXIT),
        "LTT": ("Lokmanya Tilak Terminus", 19.0700, 72.8900, EXIT),
        "BDTS": ("Bandra Terminus", 19.0620, 72.8410, EXIT),
    }, {
        "colaba": ("Colaba", 18.9067, 72.8147),
        "fort": ("Fort / Churchgate", 18.9322, 72.8264),
        "lowerparel": ("Lower Parel", 18.9980, 72.8300),
        "dadar": ("Dadar", 19.0178, 72.8478),
        "bandra": ("Bandra West", 19.0596, 72.8295),
        "kurla": ("Kurla", 19.0726, 72.8845),
        "chembur": ("Chembur", 19.0522, 72.9005),
        "andheri": ("Andheri West", 19.1364, 72.8296),
        "powai": ("Powai / IIT Bombay", 19.1334, 72.9133),
        "goregaon": ("Goregaon", 19.1663, 72.8526),
        "borivali": ("Borivali", 19.2307, 72.8567),
        "vashi": ("Vashi (Navi Mumbai)", 19.0771, 72.9986),
        "thane": ("Thane", 19.1972, 72.9722),
        "mulund": ("Mulund", 19.1726, 72.9425),
        "nerul": ("Nerul (Navi Mumbai)", 19.0330, 73.0297),
    }),
    "pune": ("Pune", "Maharashtra", {
        "PUNE": ("Pune Junction", 18.5289, 73.8744, EXIT),
    }, {
        "shivajinagar": ("Shivajinagar", 18.5308, 73.8475),
        "koregaonpark": ("Koregaon Park", 18.5362, 73.8940),
        "deccan": ("Deccan Gymkhana", 18.5167, 73.8415),
        "kothrud": ("Kothrud", 18.5074, 73.8077),
        "swargate": ("Swargate", 18.5018, 73.8636),
        "vimannagar": ("Viman Nagar", 18.5679, 73.9143),
        "hadapsar": ("Hadapsar", 18.5089, 73.9260),
        "aundh": ("Aundh", 18.5580, 73.8075),
        "baner": ("Baner", 18.5590, 73.7868),
        "hinjewadi": ("Hinjewadi", 18.5913, 73.7389),
    }),
    "kolkata": ("Kolkata", "West Bengal", {
        "HWH": ("Howrah Junction", 22.5839, 88.3425, EXIT),
        "SDAH": ("Sealdah", 22.5675, 88.3700, EXIT),
    }, {
        "howrahmaidan": ("Howrah Maidan", 22.5880, 88.3230),
        "esplanade": ("Esplanade", 22.5650, 88.3510),
        "parkstreet": ("Park Street", 22.5530, 88.3520),
        "shyambazar": ("Shyambazar", 22.6000, 88.3730),
        "ballygunge": ("Ballygunge", 22.5270, 88.3650),
        "gariahat": ("Gariahat", 22.5180, 88.3670),
        "jadavpur": ("Jadavpur University", 22.4990, 88.3710),
        "saltlake": ("Salt Lake Sector V", 22.5760, 88.4330),
        "dumdum": ("Dum Dum", 22.6210, 88.4200),
        "newtown": ("New Town", 22.5800, 88.4700),
    }),
    "bengaluru": ("Bengaluru", "Karnataka", {
        "SBC": ("KSR Bengaluru City", 12.9781, 77.5697, EXIT),
        "YPR": ("Yesvantpur Junction", 13.0237, 77.5500, EXIT),
    }, {
        "mgroad": ("MG Road", 12.9756, 77.6067),
        "malleshwaram": ("Malleshwaram", 13.0035, 77.5709),
        "iisc": ("IISc", 13.0219, 77.5671),
        "hebbal": ("Hebbal", 13.0358, 77.5970),
        "jayanagar": ("Jayanagar", 12.9250, 77.5938),
        "koramangala": ("Koramangala", 12.9352, 77.6245),
        "indiranagar": ("Indiranagar", 12.9719, 77.6412),
        "hsr": ("HSR Layout", 12.9116, 77.6474),
        "marathahalli": ("Marathahalli", 12.9569, 77.7011),
        "whitefield": ("Whitefield", 12.9698, 77.7500),
        "electroniccity": ("Electronic City", 12.8452, 77.6602),
    }),
    "chennai": ("Chennai", "Tamil Nadu", {
        "MAS": ("Chennai Central", 13.0827, 80.2757, EXIT),
        "MS": ("Chennai Egmore", 13.0780, 80.2610, EXIT),
    }, {
        "egmore": ("Egmore", 13.0732, 80.2609),
        "annanagar": ("Anna Nagar", 13.0850, 80.2101),
        "tnagar": ("T. Nagar", 13.0418, 80.2341),
        "mylapore": ("Mylapore", 13.0368, 80.2676),
        "guindy": ("Guindy", 13.0067, 80.2206),
        "adyar": ("Adyar", 13.0012, 80.2565),
        "iitm": ("IIT Madras", 12.9916, 80.2336),
        "velachery": ("Velachery", 12.9815, 80.2180),
        "omr": ("OMR (Thoraipakkam)", 12.9416, 80.2362),
        "tambaram": ("Tambaram", 12.9249, 80.1000),
        "chromepet": ("Chromepet", 12.9516, 80.1462),
    }),
    "hyderabad": ("Hyderabad", "Telangana", {
        "SC": ("Secunderabad Junction", 17.4337, 78.5016, EXIT),
        "HYB": ("Hyderabad Deccan", 17.3920, 78.4680, EXIT),
        "KCG": ("Kacheguda", 17.3890, 78.4990, EXIT),
    }, {
        "begumpet": ("Begumpet", 17.4447, 78.4664),
        "ameerpet": ("Ameerpet", 17.4375, 78.4482),
        "banjarahills": ("Banjara Hills", 17.4156, 78.4347),
        "charminar": ("Charminar", 17.3616, 78.4747),
        "ou": ("Osmania University", 17.4130, 78.5280),
        "uppal": ("Uppal", 17.4058, 78.5591),
        "kukatpally": ("Kukatpally", 17.4849, 78.4138),
        "madhapur": ("Madhapur", 17.4483, 78.3915),
        "hitech": ("HITEC City", 17.4435, 78.3772),
        "gachibowli": ("Gachibowli", 17.4401, 78.3489),
    }),
}


def build():
    """Flatten into CITIES (for the UI, sorted by name), STATIONS and ZONES lookups."""
    stations, zones, cities = {}, {}, {}
    for cid, (cname, state, st, zs) in sorted(CITIES.items(), key=lambda kv: kv[1][0]):
        cities[cid] = {"name": cname, "state": state, "stations": list(st),
                       "zones": [f"{cid}:{z}" for z in zs]}
        for code, (name, lat, lon, meetup) in st.items():
            stations[code] = {"name": f"{name} ({code})", "short": name, "code": code, "city": cid,
                              "lat": lat, "lon": lon, "meetup": meetup}
        for zid, (name, lat, lon) in zs.items():
            zones[f"{cid}:{zid}"] = {"name": name, "city": cid, "lat": lat, "lon": lon}
    return cities, stations, zones
