#!/usr/bin/env python3
"""
build.py - Static site generator for the PM Surya Ghar Solar Subsidy Calculator.

Reads data.csv (10,000 rows) and writes a static site into dist/.
Only standard-library modules are used.

Expected data.csv columns (case-insensitive; flexible aliases are accepted):
  slug, city, city_slug (optional), area/locality (optional), state (optional),
  pincode, discom, price_range, turnaround

Run:  python build.py
"""

import csv
import datetime
import html
import json
import math
import os
import re
import shutil
from collections import OrderedDict

# ----------------------------------------------------------------------------
# LOCKED CONSTANTS
# ----------------------------------------------------------------------------
SITE_URL = "https://solar-subsidy-calc.pages.dev"
SITE_NAME = "India PM Surya Ghar Solar Subsidy & Bill Savings Calculator"
DEFAULT_PHONE = "919827060887"
DISPLAY_PHONE = "+91 9827060887"
VIP_COUPON = "VIP150SOLAR"

DATA_FILE = "data.csv"
OUT_DIR = "dist"
SITEMAP_COUNT = 5  # strictly 5 split sitemaps

SISTER_PORTALS = [
    ("BBSR Solar Power", "https://bbsr-solarpower.netlify.app/"),
    ("Interior Cost Finder", "https://interior-cost-finder.pages.dev/"),
    ("Clinic Cost Finder", "https://clinic-cost-finder.pages.dev/"),
    ("Water Borewell Rates", "https://water-borewell-rates.pages.dev/"),
    ("Instant Loan Check", "https://instant-loan-check.pages.dev/"),
]

TODAY = datetime.date.today()
TODAY_ISO = TODAY.isoformat()
TODAY_LONG = TODAY.strftime("%d %B %Y")


# ----------------------------------------------------------------------------
# HELPERS
# ----------------------------------------------------------------------------
def esc(s):
    return html.escape(str(s), quote=True)


def slugify(s):
    s = re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")
    return s or "x"


def titleize(s):
    return " ".join(w.capitalize() for w in re.split(r"[-_\s]+", str(s)) if w)


def pick(row, names, default=""):
    for n in names:
        v = row.get(n)
        if v is not None and str(v).strip() != "":
            return str(v).strip()
    return default


def jsonld(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


# ----------------------------------------------------------------------------
# DATA LOADING
# ----------------------------------------------------------------------------
def load_rows():
    rows = []
    seen = set()
    with open(DATA_FILE, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for raw in reader:
            r = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
            city = pick(r, ["city", "city_name"], "India")
            city_slug = slugify(pick(r, ["city_slug", "cityslug"], city))
            area = pick(r, ["area", "locality", "neighborhood", "neighbourhood", "location", "name"])
            slug = slugify(pick(r, ["slug", "url", "page_slug"], "%s-%s" % (area or "solar", city)))
            if slug in seen:
                continue
            seen.add(slug)
            if not area:
                area = titleize(slug)
            rows.append({
                "slug": slug,
                "city": city,
                "city_slug": city_slug,
                "area": area,
                "state": pick(r, ["state"], ""),
                "pincode": pick(r, ["pincode", "pin", "pin_code"], "NA"),
                "discom": pick(r, ["discom", "electricity_board", "utility"], "Local DISCOM"),
                "price_range": pick(r, ["price_range", "price", "cost_range"], "₹1.4 - ₹6.2 Lakh (before subsidy)"),
                "turnaround": pick(r, ["turnaround", "turnaround_time", "installation_time", "delivery_time"], "15-30 days"),
            })
    return rows


# ----------------------------------------------------------------------------
# SHARED CSS / FRAGMENTS
# ----------------------------------------------------------------------------
CSS = (
    "*{box-sizing:border-box}body{margin:0;font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;"
    "color:#1b2733;background:#f6f8fb;padding-bottom:70px}a{color:#0b6b3a}"
    ".w{max-width:880px;margin:0 auto;padding:12px 14px}h1{font-size:1.6rem;line-height:1.25;margin:.4em 0}"
    "h2{font-size:1.2rem;margin:.2em 0 .6em}.bc{font-size:.85rem;color:#556}.bc a{text-decoration:none}"
    ".card{background:#fff;border:1px solid #dde4ec;border-radius:12px;padding:14px;margin:14px 0}"
    ".bd{display:inline-block;background:#e6f6ec;color:#0b6b3a;border-radius:20px;padding:3px 10px;font-size:.8rem;margin:2px 4px 2px 0}"
    ".qa{border-left:5px solid #f5a300;background:#fffbf0}.qa ul{margin:6px 0 0;padding-left:18px}"
    ".row{margin:10px 0}.row label{display:block;font-weight:600;margin-bottom:4px}"
    "input[type=range]{width:100%}select,input[type=text]{width:100%;padding:10px;border:1px solid #c5ced8;border-radius:8px;font-size:1rem}"
    ".grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}.k{background:#f1f6fb;border-radius:8px;padding:8px}"
    ".k b{display:block;font-size:1.05rem}.k small{color:#556}.sub b{color:#0b7a3b}"
    ".btn{display:block;text-align:center;text-decoration:none;font-weight:700;border-radius:10px;padding:13px;margin:8px 0;border:0;cursor:pointer;font-size:1rem;width:100%}"
    ".wa{background:#128c4a;color:#fff}.tel{background:#0b4f8a;color:#fff}.warn{background:#c62828;color:#fff}"
    ".opt{display:flex;flex-wrap:wrap;gap:6px}.opt label{background:#eef3f8;border:1px solid #c5ced8;border-radius:20px;padding:7px 12px;cursor:pointer;font-weight:500}"
    ".opt input{margin-right:4px}.vend{background:#fff4f4;border:2px dashed #c62828}"
    "table{width:100%;border-collapse:collapse;font-size:.9rem}td,th{border:1px solid #dde4ec;padding:7px;text-align:left;vertical-align:top}th{background:#eef3f8}"
    ".ok{color:#0b7a3b;font-weight:600}.no{color:#b3261e}.cp{display:none;background:#fff8e1;border:2px dashed #f5a300;padding:10px;border-radius:10px;margin-top:8px;text-align:center}"
    ".lk{columns:2;column-gap:18px;padding-left:18px;margin:6px 0}.lk li{margin:3px 0;break-inside:avoid}"
    ".st{position:fixed;left:0;right:0;bottom:0;display:flex;gap:8px;padding:8px;background:#fff;border-top:1px solid #dde4ec;z-index:9}"
    ".st a{flex:1;text-align:center;text-decoration:none;color:#fff;font-weight:700;padding:12px;border-radius:10px}"
    "footer{font-size:.8rem;color:#556;padding:10px 14px 20px;text-align:center}"
    "@media(max-width:560px){.lk{columns:1}h1{font-size:1.35rem}}"
)

SUBSIDY_ROWS = [("1 kW", "₹30,000"), ("2 kW", "₹60,000"), ("3 kW – 10 kW", "₹78,000")]

STICKY = (
    '<div class="st"><a class="tel" style="background:#0b4f8a" href="tel:+%s" data-tel>📞 Call</a>'
    '<a class="wa" style="background:#128c4a" href="https://wa.me/%s" data-wa="Hi, I need a solar subsidy quote.">💬 WhatsApp</a></div>'
) % (DEFAULT_PHONE, DEFAULT_PHONE)

# Shared JS used by every page: rewrites tel/wa links to the sponsor number if one is set.
COMMON_JS = (
    "var CFG=__CFG__;"
    "function $(i){return document.getElementById(i)}"
    "function sp(){return (typeof SPONSORS!=='undefined'&&SPONSORS[CFG.cs])||null}"
    "function ph(){var s=sp();return (s&&s.phone)||CFG.phone}"
    "function waLink(m){return 'https://wa.me/'+ph()+'?text='+encodeURIComponent(m)}"
    "function relink(){var a,i,L=document.querySelectorAll('[data-wa]');"
    "for(i=0;i<L.length;i++){L[i].href=waLink(L[i].getAttribute('data-wa'))}"
    "L=document.querySelectorAll('[data-tel]');for(i=0;i<L.length;i++){L[i].href='tel:+'+ph()}}"
)


def render_cfg(**kw):
    kw.setdefault("phone", DEFAULT_PHONE)
    return jsonld(kw)


# ----------------------------------------------------------------------------
# LANDING PAGE
# ----------------------------------------------------------------------------
LANDING_JS = r"""
(function(){
var BR={tata:68000,adani:64000,waaree:62000},RATE=7,UNITS=120,CO=0,SL=0,STEP1='',STEP2='';
function sub(k){return k<=1?30000:(k==2?60000:78000)}
function inr(n){return '₹'+Math.round(n).toLocaleString('en-IN')}
var last='';
function calc(){
 var mode=document.querySelector('input[name=mode]:checked').value;
 var bill=+$('bill').value,cap=+$('cap').value,k;
 $('billrow').style.display=mode==='bill'?'':'none';
 $('caprow').style.display=mode==='cap'?'':'none';
 $('bv').textContent=inr(bill);$('cv').textContent=cap+' kW';
 k=mode==='bill'?Math.min(10,Math.max(1,Math.round(bill/RATE/UNITS))):cap;
 var bn=$('brand'),brand=bn.value,bname=bn.options[bn.selectedIndex].text;
 var gross=k*BR[brand],s=sub(k),net=gross-s,gen=k*UNITS*RATE;
 var save=mode==='bill'?Math.min(bill,gen):gen;
 var pb=net/(save*12);
 $('rk').textContent=k+' kW';$('ra').textContent=(k*100)+' sq ft';
 $('rg').textContent=inr(gross);$('rs').textContent='-'+inr(s);
 $('rn').textContent=inr(net);$('rm').textContent=inr(save)+' / month';
 $('rp').textContent=pb.toFixed(1)+' years';
 last='Hi, I want a PM Surya Ghar solar quote.\nLocation: '+CFG.area+', '+CFG.city+' ('+CFG.pin+')\nPanel: '+bname+
  '\nRecommended size: '+k+' kW\nRoof area: '+(k*100)+' sq ft\nGross cost: '+inr(gross)+'\nGovt subsidy: -'+inr(s)+
  '\nNet payable: '+inr(net)+'\nMonthly savings: '+inr(save)+'\nPayback: '+pb.toFixed(1)+' years'+coupon();
 $('cta').href=waLink(last);
}
function coupon(){return window.__vip?'\nCoupon: '+CFG.coupon+' (Free 3D Drone/Shadow Survey + Rs 3,000 Inverter Voucher)':''}
function lead(){
 var m='Hi, solar subsidy enquiry for '+CFG.area+', '+CFG.city+'.\nProperty: '+(STEP1||'Not selected')+
  '\nTimeline: '+(STEP2||'Not selected')+coupon();
 $('lead').href=waLink(m);
}
function init(){
 relink();
 var s=sp();
 if(s&&s.name){$('vtxt').innerHTML='✅ Sponsored by <b></b> — official solar partner for '+CFG.city;$('vtxt').getElementsByTagName('b')[0].textContent=s.name;
  $('vbtn').textContent='Contact '+s.name+' on WhatsApp ➔';$('vbtn').setAttribute('data-wa','Hi '+s.name+', I found you via the '+CFG.city+' solar subsidy calculator.');relink()}
 var i,L=document.querySelectorAll('input[name=mode],#bill,#cap,#brand');
 for(i=0;i<L.length;i++){L[i].addEventListener('input',calc);L[i].addEventListener('change',calc)}
 L=document.querySelectorAll('input[name=s1]');for(i=0;i<L.length;i++)L[i].addEventListener('change',function(){STEP1=this.value;lead()});
 L=document.querySelectorAll('input[name=s2]');for(i=0;i<L.length;i++)L[i].addEventListener('change',function(){STEP2=this.value;lead()});
 $('share').addEventListener('click',function(){
  var t='☀ '+CFG.city+' PM Surya Ghar solar subsidy guide: up to ₹78,000 govt subsidy. Check your savings: '+CFG.url;
  window.open('https://wa.me/?text='+encodeURIComponent(t),'_blank');
  var b=this;b.textContent='Unlocking your coupon…';b.disabled=true;
  setTimeout(function(){window.__vip=1;b.style.display='none';$('cp').style.display='block';calc();lead()},2500)});
 var d=new Date(),M=['January','February','March','April','May','June','July','August','September','October','November','December'];
 $('fd').textContent=('0'+d.getDate()).slice(-2)+' '+M[d.getMonth()]+' '+d.getFullYear();
 calc();lead();
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();
"""

LANDING_BODY = """
<div class="w">
<nav class="bc" aria-label="Breadcrumb"><a href="/">Home</a> › <a href="/city-__CS__/">__CITY__</a> › Solar Calculator</nav>
<h1>PM Surya Ghar Solar Subsidy Calculator — __AREA__, __CITY__</h1>
<span class="bd">🔄 Subsidy &amp; Rates Verified: <span id="fd">__TODAY__</span></span>
<span class="bd">✔ Aligned with MNRE PM Surya Ghar Guidelines</span>

<section class="card qa" aria-label="Quick answer">
<h2>Quick Answer: Rooftop Solar in __AREA__, __CITY__</h2>
<ul>
<li><b>Price range:</b> __PRICE__</li>
<li><b>DISCOM:</b> __DISCOM__ — net-metering supported under the rooftop scheme</li>
<li><b>Pincode:</b> __PIN__</li>
<li><b>Typical turnaround:</b> __TURN__</li>
<li><b>Direct MNRE-listed vendor:</b> zero commission, no middleman</li>
</ul>
</section>

<section class="card" aria-label="Solar subsidy calculator">
<h2>☀ Live Subsidy &amp; Bill Savings Calculator</h2>
<div class="opt row">
<label><input type="radio" name="mode" value="bill" checked>By monthly bill</label>
<label><input type="radio" name="mode" value="cap">By system size</label>
</div>
<div class="row" id="billrow"><label>Monthly electricity bill: <span id="bv">₹3,000</span></label>
<input type="range" id="bill" min="1000" max="25000" step="500" value="3000"></div>
<div class="row" id="caprow" style="display:none"><label>System capacity: <span id="cv">3 kW</span></label>
<input type="range" id="cap" min="1" max="10" step="1" value="3"></div>
<div class="row"><label for="brand">Panel brand</label>
<select id="brand"><option value="tata">Tata Power Solar</option><option value="adani">Adani Solar</option><option value="waaree">Waaree</option></select></div>
<div class="grid">
<div class="k"><small>Recommended size</small><b id="rk">–</b></div>
<div class="k"><small>Shadow-free roof area</small><b id="ra">–</b></div>
<div class="k"><small>Gross cost</small><b id="rg">–</b></div>
<div class="k sub"><small>PM Surya Ghar subsidy</small><b id="rs">–</b></div>
<div class="k"><small>Net payable cost</small><b id="rn">–</b></div>
<div class="k"><small>Monthly bill savings</small><b id="rm">–</b></div>
<div class="k" style="grid-column:1/3"><small>Payback period</small><b id="rp">–</b></div>
</div>
<a id="cta" class="btn wa" href="https://wa.me/__PHONE__" target="_blank" rel="noopener">Send Solar Subsidy Quote on WhatsApp ➔</a>
<small>Estimates assume ~₹7/unit tariff and ~120 units/kW/month. Final quote depends on site survey and current scheme rules.</small>
</section>

<section class="card" aria-label="WhatsApp lead builder">
<h2>📋 2-Step Quick Enquiry</h2>
<div class="row"><label>Step 1 — Property type</label><div class="opt">
<label><input type="radio" name="s1" value="Independent House">Independent House</label>
<label><input type="radio" name="s1" value="Housing Society">Housing Society</label>
<label><input type="radio" name="s1" value="Commercial Roof">Commercial Roof</label></div></div>
<div class="row"><label>Step 2 — Installation timeline</label><div class="opt">
<label><input type="radio" name="s2" value="Immediate">Immediate</label>
<label><input type="radio" name="s2" value="Within 15 Days">Within 15 Days</label>
<label><input type="radio" name="s2" value="Next Month">Next Month</label></div></div>
<a id="lead" class="btn wa" href="https://wa.me/__PHONE__" target="_blank" rel="noopener">Continue on WhatsApp ➔</a>
</section>

<section class="card vend" aria-label="Solar vendor opportunity">
<h2 id="vtxt">⚠ ONLY 1 EXCLUSIVE SOLAR VENDOR SPOT LEFT FOR __CITY__</h2>
<p>Solar installer ho? __CITY__ ke 200 pages pe monopoly lo — direct subsidy &amp; rooftop leads seedha WhatsApp pe, zero commission.</p>
<a id="vbtn" class="btn warn" href="https://wa.me/__PHONE__" target="_blank" rel="noopener" data-wa="Hi, I am a solar installer. I want the exclusive __CITY__ vendor spot (200 pages).">Claim __CITY__ Vendor Spot ➔</a>
</section>

<section class="card" aria-label="Direct vendor vs middleman">
<h2>Direct MNRE Vendor vs Local Middleman</h2>
<table>
<tr><th>Point</th><th>Direct MNRE Vendor</th><th>Local Middleman</th></tr>
<tr><td>DBT subsidy guarantee</td><td class="ok">Applied via portal, direct to your bank</td><td class="no">Often unclear / delayed</td></tr>
<tr><td>Panels</td><td class="ok">Tier-1 Mono PERC / TopCon</td><td class="no">Mixed or unbranded stock</td></tr>
<tr><td>DISCOM net-metering</td><td class="ok">Handled with fixed timeline</td><td class="no">Customer follows up</td></tr>
</table>
<h2 style="margin-top:14px">3-Point Subsidy Safety Checklist</h2>
<ol>
<li>Register on the <b>pmsuryaghar.gov.in</b> portal yourself.</li>
<li>Insist on <b>ALMM-listed</b> panels and inverter.</li>
<li>Confirm <b>__DISCOM__</b> feasibility and net-meter installation.</li>
</ol>
</section>

<section class="card" aria-label="National subsidy slabs">
<h2>PM Surya Ghar Subsidy Slabs</h2>
<table><tr><th>Capacity</th><th>Central subsidy</th></tr>__SLABS__</table>
</section>

<section class="card" aria-label="Group share coupon">
<h2>🎁 Share &amp; Unlock VIP Coupon</h2>
<p>Share this __CITY__ solar subsidy guide in your WhatsApp groups to unlock a bonus coupon.</p>
<button id="share" class="btn wa" type="button">Share on WhatsApp Groups &amp; Unlock ➔</button>
<div id="cp" class="cp"><b>__COUPON__</b><br>Free 3D Drone/Shadow Roof Survey + ₹3,000 Inverter Upgrade Voucher<br>
<small>Auto-attached to your WhatsApp enquiry.</small></div>
</section>

<section class="card" aria-label="More calculators">
<h2>More Solar Subsidy Calculators in __CITY__</h2>
<ul class="lk">__SAME__</ul>
<h2>Nearby Cities</h2>
<ul class="lk">__NEAR__</ul>
<p><a href="/city-__CS__/">All __CITY__ solar calculators ›</a></p>
</section>
</div>
<footer>© __YEAR__ __SITE__ · __DPHONE__ · Estimates are indicative; confirm current subsidy rules at pmsuryaghar.gov.in.</footer>
__STICKY__
"""


def build_landing(row, same_links, near_links):
    slug, city, cs, area = row["slug"], row["city"], row["city_slug"], row["area"]
    url = "%s/%s/" % (SITE_URL, slug)
    title = "Solar Subsidy Calculator %s, %s | PM Surya Ghar ₹78,000" % (area, city)
    if len(title) > 70:
        title = "Solar Subsidy Calculator %s | PM Surya Ghar" % area
    desc = ("Calculate PM Surya Ghar subsidy (up to ₹78,000), net cost and bill savings for %s, %s (%s). "
            "DISCOM: %s. Price: %s. Turnaround: %s." % (area, city, row["pincode"], row["discom"], row["price_range"], row["turnaround"]))[:300]

    faq = {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": "How much PM Surya Ghar subsidy can I get in %s?" % city,
             "acceptedAnswer": {"@type": "Answer", "text": "The central subsidy is ₹30,000 for 1 kW, ₹60,000 for 2 kW and ₹78,000 for 3 kW to 10 kW rooftop systems."}},
            {"@type": "Question", "name": "What is the price range for rooftop solar in %s, %s?" % (area, city),
             "acceptedAnswer": {"@type": "Answer", "text": "Indicative price range: %s (before subsidy)." % row["price_range"]}},
            {"@type": "Question", "name": "How long does installation take in %s?" % area,
             "acceptedAnswer": {"@type": "Answer", "text": "Typical turnaround is %s, including %s net-metering coordination." % (row["turnaround"], row["discom"])}},
        ],
    }
    biz = {
        "@context": "https://schema.org", "@type": "LocalBusiness",
        "name": "%s - %s" % (SITE_NAME, city), "url": url, "telephone": "+" + DEFAULT_PHONE,
        "areaServed": {"@type": "City", "name": city},
        "address": {"@type": "PostalAddress", "addressLocality": city, "postalCode": row["pincode"], "addressCountry": "IN"},
    }

    body = LANDING_BODY
    rep = {
        "__CS__": esc(cs), "__CITY__": esc(city), "__AREA__": esc(area), "__TODAY__": TODAY_LONG,
        "__PRICE__": esc(row["price_range"]), "__DISCOM__": esc(row["discom"]), "__PIN__": esc(row["pincode"]),
        "__TURN__": esc(row["turnaround"]), "__PHONE__": DEFAULT_PHONE, "__COUPON__": VIP_COUPON,
        "__SAME__": same_links, "__NEAR__": near_links, "__YEAR__": str(TODAY.year), "__SITE__": esc(SITE_NAME),
        "__DPHONE__": DISPLAY_PHONE, "__STICKY__": STICKY,
        "__SLABS__": "".join("<tr><td>%s</td><td>%s</td></tr>" % r for r in SUBSIDY_ROWS),
    }
    for k, v in rep.items():
        body = body.replace(k, v)

    cfg = render_cfg(cs=cs, city=city, area=area, pin=row["pincode"], url=url, coupon=VIP_COUPON)
    js = COMMON_JS.replace("__CFG__", cfg) + LANDING_JS

    return (
        '<!DOCTYPE html><html lang="en-IN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>%s</title>"
        '<meta name="description" content="%s">'
        '<link rel="canonical" href="%s" />'
        '<meta name="robots" content="index,follow,max-snippet:-1">'
        '<meta property="og:type" content="website"><meta property="og:title" content="%s">'
        '<meta property="og:description" content="%s"><meta property="og:url" content="%s">'
        '<meta property="og:site_name" content="%s"><meta property="og:locale" content="en_IN">'
        '<meta name="theme-color" content="#0b6b3a">'
        "<style>%s</style>"
        '<script type="application/ld+json">%s</script>'
        '<script type="application/ld+json">%s</script>'
        "</head><body>%s"
        "<script>%s</script>"
        "<script>\n/* Sponsor override: switch any city's pages to a paying vendor without rebuilding.\n"
        '   Example: SPONSORS["%s"]={name:"ABC Solar",phone:"919999999999"}; */\n'
        "var SPONSORS = {};\n</script>"
        "</body></html>"
    ) % (esc(title), esc(desc), url, esc(title), esc(desc), url, esc(SITE_NAME), CSS,
         jsonld(faq), jsonld(biz), body, js, cs)


# ----------------------------------------------------------------------------
# CITY HUB PAGE
# ----------------------------------------------------------------------------
def build_city_hub(city, cs, pages, discoms):
    url = "%s/city-%s/" % (SITE_URL, cs)
    title = "Solar Subsidy Calculators in %s | PM Surya Ghar" % city
    desc = "%d solar subsidy & bill savings calculators for %s. DISCOM: %s. Up to ₹78,000 PM Surya Ghar subsidy." % (
        len(pages), city, ", ".join(sorted(discoms))[:120])
    links = "".join('<li><a href="/%s/">%s</a> <small>(%s)</small></li>' % (
        esc(p["slug"]), esc(p["area"]), esc(p["pincode"])) for p in pages)
    biz = {"@context": "https://schema.org", "@type": "LocalBusiness", "name": "%s - %s" % (SITE_NAME, city),
           "url": url, "telephone": "+" + DEFAULT_PHONE, "areaServed": {"@type": "City", "name": city}}
    cfg = render_cfg(cs=cs, city=city)
    js = COMMON_JS.replace("__CFG__", cfg) + "document.addEventListener('DOMContentLoaded',relink);"
    body = (
        '<div class="w"><nav class="bc"><a href="/">Home</a> › %s</nav>'
        "<h1>Solar Subsidy &amp; Savings Calculators in %s</h1>"
        '<span class="bd">🔄 Updated: %s</span>'
        '<div class="card qa"><b>DISCOM:</b> %s<br><b>PM Surya Ghar subsidy:</b> ₹30,000 (1 kW) · ₹60,000 (2 kW) · ₹78,000 (3–10 kW)</div>'
        '<a class="btn wa" href="https://wa.me/%s" data-wa="Hi, I need a solar subsidy quote in %s.">Get %s Solar Quote on WhatsApp ➔</a>'
        '<div class="card"><h2>All %d %s Solar Calculators</h2><ul class="lk">%s</ul></div></div>'
        "<footer>© %d %s · %s</footer>%s"
    ) % (esc(city), esc(city), TODAY_LONG, esc(", ".join(sorted(discoms))), DEFAULT_PHONE, esc(city),
         esc(city), len(pages), esc(city), links, TODAY.year, esc(SITE_NAME), DISPLAY_PHONE, STICKY)
    return (
        '<!DOCTYPE html><html lang="en-IN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>%s</title><meta name=\"description\" content=\"%s\">"
        '<link rel="canonical" href="%s" />'
        '<meta property="og:type" content="website"><meta property="og:title" content="%s">'
        '<meta property="og:description" content="%s"><meta property="og:url" content="%s">'
        "<style>%s</style><script type=\"application/ld+json\">%s</script></head><body>%s<script>%s</script></body></html>"
    ) % (esc(title), esc(desc), url, esc(title), esc(desc), url, CSS, jsonld(biz), body, js)


# ----------------------------------------------------------------------------
# HOMEPAGE
# ----------------------------------------------------------------------------
HOME_JS = r"""
function sub(k){return k<=1?30000:(k==2?60000:78000)}
document.addEventListener('DOMContentLoaded',function(){
 relink();
 var q=$('q'),kw=$('kw'),out=$('out'),go=$('go'),cities=CFG.cities;
 function upd(){
  var v=q.value.trim().toLowerCase(),k=+kw.value,m=null,i;
  for(i=0;i<cities.length;i++){if(cities[i][0].toLowerCase()===v){m=cities[i];break}}
  if(!m&&v){for(i=0;i<cities.length;i++){if(cities[i][0].toLowerCase().indexOf(v)===0){m=cities[i];break}}}
  var s='₹'+sub(k).toLocaleString('en-IN');
  out.textContent=k+' kW system: PM Surya Ghar subsidy '+s+(m?' · '+m[0]+' calculators ready':'');
  go.style.display=m?'block':'none';if(m)go.href='/city-'+m[1]+'/';
 }
 q.addEventListener('input',upd);kw.addEventListener('change',upd);upd();
});
"""


def build_home(cities):
    url = SITE_URL + "/"
    title = "PM Surya Ghar Solar Subsidy Calculator India | Up to ₹78,000"
    desc = ("Free PM Surya Ghar subsidy & solar bill savings calculators for %d Indian cities. "
            "₹30,000 for 1 kW, ₹60,000 for 2 kW, ₹78,000 for 3–10 kW." % len(cities))
    city_links = "".join('<li><a href="/city-%s/">%s</a></li>' % (esc(cs), esc(c)) for c, cs, _ in cities)
    portals = "".join('<li><a href="%s" rel="noopener" target="_blank">%s</a></li>' % (u, esc(n)) for n, u in SISTER_PORTALS)
    opts = "".join('<option value="%d">%d kW</option>' % (i, i) for i in range(1, 11))
    cfg = render_cfg(cs="home", cities=[[c, cs] for c, cs, _ in cities])
    js = COMMON_JS.replace("__CFG__", cfg) + HOME_JS
    site_ld = {"@context": "https://schema.org", "@type": "WebSite", "name": SITE_NAME, "url": url}
    biz = {"@context": "https://schema.org", "@type": "LocalBusiness", "name": SITE_NAME, "url": url,
           "telephone": "+" + DEFAULT_PHONE, "areaServed": {"@type": "Country", "name": "India"}}
    body = (
        '<div class="w"><h1>%s</h1><span class="bd">🔄 Subsidy &amp; Rates Verified: %s</span>'
        '<span class="bd">✔ Aligned with MNRE PM Surya Ghar Guidelines</span>'
        '<div class="card"><h2>🔎 Find Your City &amp; Subsidy</h2>'
        '<div class="row"><input type="text" id="q" list="cl" placeholder="Type your city (e.g. Bhubaneswar)" autocomplete="off">'
        '<datalist id="cl">%s</datalist></div>'
        '<div class="row"><select id="kw">%s</select></div>'
        '<p id="out" class="ok"></p><a id="go" class="btn wa" style="display:none" href="#">Open City Calculators ➔</a></div>'
        '<div class="card"><h2>National PM Surya Ghar Subsidy Slabs</h2><table><tr><th>Capacity</th><th>Central subsidy</th></tr>%s</table></div>'
        '<a class="btn tel" href="tel:+%s" data-tel>📞 Call %s</a>'
        '<a class="btn wa" href="https://wa.me/%s" data-wa="Hi, I need a solar subsidy quote.">💬 WhatsApp Us</a>'
        '<div class="card"><h2>All %d City Hubs</h2><ul class="lk">%s</ul></div>'
        '<div class="card"><h2>Our Other Portals</h2><ul>%s</ul></div></div>'
        "<footer>© %d %s · %s</footer>%s"
    ) % (esc(SITE_NAME), TODAY_LONG, "".join('<option value="%s">' % esc(c) for c, _, _ in cities), opts,
         "".join("<tr><td>%s</td><td>%s</td></tr>" % r for r in SUBSIDY_ROWS),
         DEFAULT_PHONE, DISPLAY_PHONE, DEFAULT_PHONE, len(cities), city_links, portals,
         TODAY.year, esc(SITE_NAME), DISPLAY_PHONE, STICKY)
    return (
        '<!DOCTYPE html><html lang="en-IN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>%s</title><meta name=\"description\" content=\"%s\">"
        '<link rel="canonical" href="%s" />'
        '<meta property="og:type" content="website"><meta property="og:title" content="%s">'
        '<meta property="og:description" content="%s"><meta property="og:url" content="%s">'
        "<style>%s</style><script type=\"application/ld+json\">%s</script>"
        '<script type="application/ld+json">%s</script></head><body>%s<script>%s</script></body></html>'
    ) % (esc(title), esc(desc), url, esc(title), esc(desc), url, CSS, jsonld(site_ld), jsonld(biz), body, js)


# ----------------------------------------------------------------------------
# SITEMAPS
# ----------------------------------------------------------------------------
def build_sitemaps(all_urls):
    chunk = math.ceil(len(all_urls) / SITEMAP_COUNT)
    for i in range(SITEMAP_COUNT):
        part = all_urls[i * chunk:(i + 1) * chunk]
        xml = ['<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n']
        for u in part:
            xml.append("<url><loc>%s</loc><lastmod>%s</lastmod></url>\n" % (esc(u), TODAY_ISO))
        xml.append("</urlset>\n")
        write(os.path.join(OUT_DIR, "sitemap-%d.xml" % (i + 1)), "".join(xml))
    idx = ['<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n']
    for i in range(1, SITEMAP_COUNT + 1):
        idx.append("<sitemap><loc>%s/sitemap-%d.xml</loc><lastmod>%s</lastmod></sitemap>\n" % (SITE_URL, i, TODAY_ISO))
    idx.append("</sitemapindex>\n")
    write(os.path.join(OUT_DIR, "sitemap.xml"), "".join(idx))
    write(os.path.join(OUT_DIR, "robots.txt"),
          "User-agent: *\nAllow: /\nSitemap: %s/sitemap.xml\n" % SITE_URL)


# ----------------------------------------------------------------------------
# MAIN
# ----------------------------------------------------------------------------
def nearby_cities(city_keys, state_of, idx, n=4):
    me = city_keys[idx]
    cand = [(0 if state_of[c] and state_of[c] == state_of[me] else 1, abs(i - idx), c)
            for i, c in enumerate(city_keys) if c != me]
    cand.sort()
    return [c for _, _, c in cand[:n]]


def main():
    if not os.path.exists(DATA_FILE):
        raise SystemExit("data.csv not found next to build.py")
    rows = load_rows()
    if not rows:
        raise SystemExit("data.csv has no usable rows")

    if os.path.isdir(OUT_DIR):
        shutil.rmtree(OUT_DIR)
    os.makedirs(OUT_DIR)

    by_city = OrderedDict()
    for r in rows:
        by_city.setdefault(r["city_slug"], []).append(r)
    city_keys = list(by_city.keys())
    state_of = {c: by_city[c][0]["state"] for c in city_keys}

    all_urls = [SITE_URL + "/"]
    cities_meta = []

    for idx, cs in enumerate(city_keys):
        pages = by_city[cs]
        city = pages[0]["city"]
        discoms = {p["discom"] for p in pages}
        cities_meta.append((city, cs, len(pages)))

        write(os.path.join(OUT_DIR, "city-" + cs, "index.html"), build_city_hub(city, cs, pages, discoms))
        all_urls.append("%s/city-%s/" % (SITE_URL, cs))

        near_keys = nearby_cities(city_keys, state_of, idx) if len(city_keys) > 1 else []
        near_links = "".join(
            '<li><a href="/%s/">Solar Calculator %s</a></li>' % (
                esc(by_city[k][idx % len(by_city[k])]["slug"]), esc(by_city[k][0]["city"]))
            for k in near_keys)

        n = len(pages)
        for i, p in enumerate(pages):
            same = [pages[(i + j) % n] for j in range(1, min(4, n - 1) + 1)] if n > 1 else []
            same_links = "".join('<li><a href="/%s/">%s</a></li>' % (esc(s["slug"]), esc(s["area"])) for s in same)
            write(os.path.join(OUT_DIR, p["slug"], "index.html"), build_landing(p, same_links, near_links))
            all_urls.append("%s/%s/" % (SITE_URL, p["slug"]))

    write(os.path.join(OUT_DIR, "index.html"), build_home(cities_meta))
    build_sitemaps(all_urls)

    print("Built %d landing pages, %d city hubs, 1 homepage = %d URLs" % (len(rows), len(city_keys), len(all_urls)))
    print("Sitemaps: sitemap-1.xml .. sitemap-%d.xml + sitemap.xml + robots.txt" % SITEMAP_COUNT)


if __name__ == "__main__":
    main()
