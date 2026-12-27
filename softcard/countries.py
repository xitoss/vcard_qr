"""Countries (ISO 3166-1 alpha-2) and currencies (ISO 4217) for jobs.

COUNTRIES keeps the order of the names; CURRENCY_OF suggests a currency for a
country in the job form (only a suggestion: the owner can choose any).
"""

from typing import Dict

_COUNTRIES = """
AF Afghanistan|AL Albania|DZ Algeria|AD Andorra|AO Angola|AG Antigua and Barbuda|AR Argentina|AM Armenia|AU Australia|
AT Austria|AZ Azerbaijan|BS Bahamas|BH Bahrain|BD Bangladesh|BB Barbados|BY Belarus|BE Belgium|BZ Belize|BJ Benin|
BT Bhutan|BO Bolivia|BA Bosnia and Herzegovina|BW Botswana|BR Brazil|BN Brunei|BG Bulgaria|BF Burkina Faso|BI Burundi|
CV Cabo Verde|KH Cambodia|CM Cameroon|CA Canada|CF Central African Republic|TD Chad|CL Chile|CN China|CO Colombia|
KM Comoros|CG Congo|CD Congo (Democratic Republic)|CR Costa Rica|CI Côte d'Ivoire|HR Croatia|CU Cuba|CY Cyprus|
CZ Czechia|DK Denmark|DJ Djibouti|DM Dominica|DO Dominican Republic|EC Ecuador|EG Egypt|SV El Salvador|
GQ Equatorial Guinea|ER Eritrea|EE Estonia|SZ Eswatini|ET Ethiopia|FJ Fiji|FI Finland|FR France|GA Gabon|GM Gambia|
GE Georgia|DE Germany|GH Ghana|GR Greece|GD Grenada|GT Guatemala|GN Guinea|GW Guinea-Bissau|GY Guyana|HT Haiti|
HN Honduras|HK Hong Kong|HU Hungary|IS Iceland|IN India|ID Indonesia|IR Iran|IQ Iraq|IE Ireland|IL Israel|IT Italy|
JM Jamaica|JP Japan|JO Jordan|KZ Kazakhstan|KE Kenya|KI Kiribati|XK Kosovo|KW Kuwait|KG Kyrgyzstan|LA Laos|LV Latvia|
LB Lebanon|LS Lesotho|LR Liberia|LY Libya|LI Liechtenstein|LT Lithuania|LU Luxembourg|MO Macao|MG Madagascar|MW Malawi|
MY Malaysia|MV Maldives|ML Mali|MT Malta|MH Marshall Islands|MR Mauritania|MU Mauritius|MX Mexico|FM Micronesia|
MD Moldova|MC Monaco|MN Mongolia|ME Montenegro|MA Morocco|MZ Mozambique|MM Myanmar|NA Namibia|NR Nauru|NP Nepal|
NL Netherlands|NZ New Zealand|NI Nicaragua|NE Niger|NG Nigeria|KP North Korea|MK North Macedonia|NO Norway|OM Oman|
PK Pakistan|PW Palau|PS Palestine|PA Panama|PG Papua New Guinea|PY Paraguay|PE Peru|PH Philippines|PL Poland|
PT Portugal|PR Puerto Rico|QA Qatar|RO Romania|RU Russia|RW Rwanda|KN Saint Kitts and Nevis|LC Saint Lucia|
VC Saint Vincent and the Grenadines|WS Samoa|SM San Marino|ST São Tomé and Príncipe|SA Saudi Arabia|SN Senegal|
RS Serbia|SC Seychelles|SL Sierra Leone|SG Singapore|SK Slovakia|SI Slovenia|SB Solomon Islands|SO Somalia|
ZA South Africa|KR South Korea|SS South Sudan|ES Spain|LK Sri Lanka|SD Sudan|SR Suriname|SE Sweden|CH Switzerland|
SY Syria|TW Taiwan|TJ Tajikistan|TZ Tanzania|TH Thailand|TL Timor-Leste|TG Togo|TO Tonga|TT Trinidad and Tobago|
TN Tunisia|TR Türkiye|TM Turkmenistan|TV Tuvalu|UG Uganda|UA Ukraine|AE United Arab Emirates|GB United Kingdom|
US United States|UY Uruguay|UZ Uzbekistan|VU Vanuatu|VA Vatican City|VE Venezuela|VN Vietnam|YE Yemen|ZM Zambia|ZW Zimbabwe
"""
COUNTRIES: Dict[str, str] = dict(item.strip().split(" ", 1) for item in _COUNTRIES.replace("\n", "").split("|"))

_CURRENCIES = """
AED UAE dirham|AUD Australian dollar|BDT Bangladeshi taka|BHD Bahraini dinar|BRL Brazilian real|CAD Canadian dollar|
CHF Swiss franc|CNY Chinese yuan|EGP Egyptian pound|EUR Euro|GBP British pound|GHS Ghanaian cedi|HKD Hong Kong dollar|
IDR Indonesian rupiah|INR Indian rupee|JPY Japanese yen|KES Kenyan shilling|KRW South Korean won|KWD Kuwaiti dinar|
LKR Sri Lankan rupee|MXN Mexican peso|MYR Malaysian ringgit|NGN Nigerian naira|NPR Nepalese rupee|NZD New Zealand dollar|
OMR Omani rial|PHP Philippine peso|PKR Pakistani rupee|QAR Qatari riyal|SAR Saudi riyal|SGD Singapore dollar|
THB Thai baht|TRY Turkish lira|TWD New Taiwan dollar|USD US dollar|VND Vietnamese dong|ZAR South African rand
"""
CURRENCIES: Dict[str, str] = dict(item.strip().split(" ", 1) for item in _CURRENCIES.replace("\n", "").split("|"))

CURRENCY_OF = {
    "AE": "AED", "AU": "AUD", "BD": "BDT", "BH": "BHD", "BR": "BRL", "CA": "CAD", "CH": "CHF", "CN": "CNY", "EG": "EGP",
    "GB": "GBP", "GH": "GHS", "HK": "HKD", "ID": "IDR", "IN": "INR", "JP": "JPY", "KE": "KES", "KR": "KRW", "KW": "KWD",
    "LK": "LKR", "MX": "MXN", "MY": "MYR", "NG": "NGN", "NP": "NPR", "NZ": "NZD", "OM": "OMR", "PH": "PHP", "PK": "PKR",
    "QA": "QAR", "SA": "SAR", "SG": "SGD", "TH": "THB", "TR": "TRY", "TW": "TWD", "US": "USD", "VN": "VND", "ZA": "ZAR",
    **{c: "EUR" for c in ("AT", "BE", "HR", "CY", "EE", "FI", "FR", "DE", "GR", "IE", "IT", "LV", "LT", "LU", "MT", "NL",
                          "PT", "SK", "SI", "ES")},
}
