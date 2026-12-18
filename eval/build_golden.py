"""Authoring script for eval/golden.jsonl. Questions are hand-written in an agent's voice; this script only attaches
source groups (every doc that contains the key fact and is visible to the asker) and assigns a seeded dev/test split.

Source semantics: `expected_sources` is a list of GROUPS. A group is satisfied if ANY doc in it is retrieved.
Recall@k = satisfied groups / groups. Restricted and unanswerable items have no groups.
"""
import json, random, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rag.ingest import load_documents
from rag.access import visible

DOCS = load_documents(); BY_ID = {d["doc_id"]: d for d in DOCS}
norm = lambda s: re.sub(r"\s+", " ", s.lower())

def find(sel):
    k, *r = sel.split(":", 1) if sel.split(":")[0] in ("W", "TS") else sel.split(":")
    if k == "M": return f"M-{r[0]}" + (f"-{r[1]}" if len(r) > 1 and r[1] else "")
    if k == "RN": return f"RN-{r[0]}-{r[1]}"
    if k == "W":
        m = [d["doc_id"] for d in DOCS if d["type"] == "wiki" and r[0].lower() in d["title"].lower()]
        assert len(m) == 1, (sel, m); return m[0]
    if k == "T": return r[0]
    if k == "TS":
        m = [d["doc_id"] for d in DOCS if d["type"] == "ticket" and r[0].lower() in d["title"].lower()]
        assert len(m) == 1, (sel, m); return m[0]
    raise ValueError(sel)

def group(sel, needle, role):
    pid = find(sel); p = BY_ID[pid]; assert norm(needle) in norm(p["text"]), (pid, needle)
    g = [pid] + [d["doc_id"] for d in DOCS if d["doc_id"] != pid and d["product"] == p["product"] and visible(d["access"], role)
                 and norm(needle) in norm(d["text"]) and d["status"] != "superseded" and d["access"] != "restricted"]
    return g

ITEMS = []
def add(type_, q, role, facts, src=(), conflict=False, no_winner=False, answerable=True, restricted=()):
    ITEMS.append(dict(type=type_, question=q, role=role, expected_facts=facts, _src=list(src), expect_conflict=conflict,
                      no_winner=no_winner, answerable=answerable, restricted_sources=[find(x) for x in restricted]))

# ---- exact code / SKU (16)
E_ = "exact_code"
add(E_, "VX-100 showing E-4021, what does that one mean?", "l1", ["LAN port overcurrent protection tripped", "damaged cable on LAN port 3 or 4"], [("M:VX-100:v2", "overcurrent")])
add(E_, "customer says E-4012 on their VX-100, internet keeps dropping", "l1", ["upstream modem forced to a fixed speed", "set modem to auto-negotiate or WAN link 100M Full"], [("M:VX-100:v2", "auto-negotiate")])
add(E_, "NB-60 E-7110 - do we have to power it off to swap the disk?", "l1", ["No, the trays are hot-swap", "identify the bay in Storage Manager"], [("M:NB-60", "hot-swap the tray")])
add(E_, "NB-50 throwing E-7010. Can they pull the drive live?", "l1", ["No, power off first because the bays are not hot-swap", "back up the data first"], [("M:NB-50:v2", "power off the nb-50 before swapping")])
add(E_, "E-5230 on a VX-200, what's the fix", "l1", ["VLAN table is full", "delete unused VLANs or consolidate"], [("M:VX-200:v2", "delete unused vlans")])
add(E_, "VX-300 E-6022, which port does it need open to the controller?", "l1", ["TCP 8883", "check DNS resolves the controller"], [("M:VX-300", "8883")])
add(E_, "BC-7 E-9301 - can we just turn off secure boot?", "l1", ["No, do not disable secure boot", "re-flash a signed image using recovery mode", "escalate to L2 if recovery fails"], [("M:BC-7", "do not disable secure boot")])
add(E_, "PG-10 E-8301, what do I tell the customer to do right now?", "l1", ["unplug from mains and disconnect the load", "do not open the case or recharge", "escalate to L2"], [("M:PG-10:v2", "unplug the pg-10 from mains")])
add(E_, "what is E-3010 in Veltrix Manager", "l1", ["license expired", "upload the renewed license under Admin > License", "restart the service"], [("M:VM", "upload the renewed license")])
add(E_, "E-3021 on Veltrix Manager, discovery finds nothing", "l1", ["allow UDP 5353 between server and device VLAN", "or add devices by IP"], [("M:VM", "5353")])
add(E_, "E-4105 on a VX-100 after a power cut, it boots with default settings", "l1", ["configuration checksum mismatch", "restore the latest backup", "factory reset if no backup"], [("M:VX-100:v2", "restore the latest backup")])
add(E_, "E-5011 on the 10G port of a VX-200 with a third party transceiver", "l1", ["SFP+ module unsupported", "use a Veltrix-certified SFP+"], [("M:VX-200:v2", "certified sfp+")])
add(E_, "E-9105 on BC-7 probes", "l1", ["calibration drift", "recalibrate in Settings > Probes", "replace the probe if it returns"], [("M:BC-7", "recalibrate the probe")])
add(E_, "E-7501 on the NB-60, it started rebuilding on its own", "l1", ["hot spare activated", "replace the failed drive and assign a new hot spare"], [("M:NB-60", "hot spare")])
add(E_, "is the VX-100E the same thing as a VX-100?", "l1", ["No, the VX-100E has 4 x 2.5GbE LAN ports and a 24 W power supply", "use the VX-100 manual for everything else"], [("W:VX-100: FAQ", "vx-100e")])
add(E_, "E-7121 on an NB-60, how is that different to E-7021 on the NB-50?", "l1", ["NB-60: RAID degraded, replace the failed drive in its hot-swap tray with no shutdown", "NB-50 needs power off to replace the drive"], [("M:NB-60", "no shutdown is needed"), ("M:NB-50:v2", "power off, replace the failed drive")])

# ---- paraphrased troubleshooting (18)
P_ = "paraphrase"
add(P_, "customer's router drops the internet every few minutes and the WAN light is amber", "l1", ["upstream modem speed mismatch", "set modem to auto-negotiate"], [("M:VX-100:v2", "auto-negotiate")])
add(P_, "LAN 3 and 4 went dead on the VX-100 after the customer plugged in a dodgy cable", "l1", ["overcurrent protection", "unplug all LAN cables, power-cycle, reconnect one by one"], [("M:VX-100:v2", "unplug all cables from lan ports")])
add(P_, "NB-50 shares vanished after a power outage", "l1", ["file system not cleanly unmounted", "Repair the volume in Storage Manager and wait for the check"], [("M:NB-50:v2", "repair on the volume")])
add(P_, "access point has a red light and clients can't connect, it can't find the controller", "l1", ["controller unreachable", "open TCP 8883 and check DNS"], [("M:VX-300", "8883")])
add(P_, "UPS beeps every 30 seconds after a self test", "l1", ["battery self-test failed", "charge for 8 hours and retest, replace the battery if it fails again"], [("M:PG-10:v2", "charge the battery for 8 hours")])
add(P_, "the switch got really loud and then started shutting ports down", "l1", ["fan failure", "replace the fan tray, RMA if the new tray fails"], [("M:VX-200:v2", "replace the fan tray")])
add(P_, "5GHz wifi drops for about a minute at random times", "l1", ["radar event on a DFS channel", "use a non-DFS channel (36 to 48)"], [("M:VX-300", "non-dfs")])
add(P_, "devices on the LAN can't get an address from the router any more", "l1", ["DHCP pool exhausted", "enlarge the pool", "reduce lease from 24 hours to 2 hours"], [("M:VX-100:v2", "lease time")])
add(P_, "temperature readings from the sensor hub are a few degrees out", "l1", ["calibration drift", "recalibrate the probe"], [("M:BC-7", "recalibrate the probe")])
add(P_, "write speed on the NB-60 has tanked recently", "l1", ["write-cache battery low", "replace the cache battery module", "write-through mode until then"], [("M:NB-60", "cache battery")])
add(P_, "UPS case is hot and looks puffed up", "l1", ["battery over-temperature or swelling", "unplug from mains immediately", "escalate to L2"], [("M:PG-10:v2", "unplug the pg-10 from mains")])
add(P_, "PoE cameras keep rebooting on the managed switch", "l1", ["PoE budget exceeded", "check per-port draw in PoE > Status", "move devices or lower priority"], [("M:VX-200:v2", "poe > status")])
add(P_, "Veltrix Manager can't see any of the devices on the other VLAN", "l1", ["discovery blocked", "allow UDP 5353 or add devices by IP"], [("M:VM", "5353")])
add(P_, "browser warns about the certificate on the Manager web page", "l1", ["certificate chain invalid", "upload the full chain including the intermediate certificate"], [("M:VM", "intermediate certificate")])
add(P_, "sensor hub ring is blinking yellow and nothing shows in the dashboard", "l1", ["cloud sync failed", "check internet access and allow outbound TCP 443"], [("M:BC-7", "tcp 443")])
add(P_, "router firmware update died at 90 percent", "l1", ["image corrupt or not signed", "do not power off", "re-download and verify SHA-256", "recovery mode if it fails again"], [("M:VX-100:v2", "sha-256 checksum")])
add(P_, "access point keeps rebooting when the office is busy", "l1", ["PoE input undervoltage", "use a PoE+ (802.3at) port or injector, not 802.3af"], [("M:VX-300", "802.3at")])
add(P_, "UPS dropped to bypass and beeps non stop", "l1", ["output overload", "unplug the largest loads and stay under 600 W"], [("M:PG-10:v2", "keep total load below 600 w")])

# ---- multi-source (10)
M_ = "multi_source"
add(M_, "customer's VX-300 drops 5GHz clients every few minutes, and they also ask which channels to use on 2.4GHz", "l1", ["radar on DFS channel: use a non-DFS 5 GHz channel (36 to 48)", "2.4 GHz channels 1, 6 and 11"], [("M:VX-300", "non-dfs"), ("W:Wi-Fi channel planning", "1, 6 and 11")])
add(M_, "PG-10 shows the spanner icon, is the battery covered by warranty?", "l1", ["battery replacement due (E-8230): order a replacement kit, replace within 30 days", "battery warranty is 12 months"], [("M:PG-10:v2", "replacement battery kit"), ("W:Warranty periods", "12 months on the battery")])
add(M_, "what changed about PoE on the VX-200 in 2.0 and what do I do about E-5024?", "l1", ["PoE budget raised from 240 W to 370 W in 2.0", "E-5024: check per-port draw, move devices or lower priority"], [("RN:VX-200:2.0", "370 w"), ("M:VX-200:v2", "poe > status")])
add(M_, "BC-7 is dead with E-9301 and I need to re-flash it, how do I check the image is genuine?", "l1", ["re-flash a signed image in recovery mode, do not disable secure boot", "verify the SHA-256 checksum (sha256sum or certutil)"], [("M:BC-7", "recovery mode"), ("W:Verifying firmware checksums", "sha256sum")])
add(M_, "NB-60 has a degraded RAID, E-7121. What do we do and is it an RMA if the drive is dead?", "l1", ["replace the failed drive in its hot-swap tray, no shutdown needed", "RMA: confirm warranty from serial, collect a diagnostic bundle, create the RMA in the portal"], [("M:NB-60", "no shutdown is needed"), ("W:RMA process", "diagnostic bundle")])
add(M_, "firmware update on a VX-100 failed with E-4402, customer is on Windows - how do they verify the file?", "l1", ["download the image again and verify SHA-256", "on Windows use certutil -hashfile image.bin SHA256"], [("M:VX-100:v2", "sha-256 checksum"), ("W:Verifying firmware checksums", "certutil")])
add(M_, "Veltrix Manager upgrade died with E-3105. Do I escalate and what do I attach?", "l1", ["do not restart the service, restore the pre-upgrade backup, escalate to L2", "E-3105 is on the escalation list; attach the diagnostic bundle"], [("M:VM", "pre-upgrade database backup"), ("W:L1 to L2 escalation checklist", "e-3105")])
add(M_, "what warranty does a VX-300 have and how do I read the serial to check its age?", "l1", ["VX-300 has a 3-year warranty", "serial format: family, year, week and day code, unit"], [("W:Warranty periods", "3-year warranty"), ("W:How to read a Veltrix serial", "year")])
add(M_, "swollen PG-10, E-8301. After making it safe what's the return process?", "l1", ["unplug, do not open or recharge, escalate to L2", "RMA process: warranty check, diagnostic bundle, portal RMA, prepaid label", "return shipping and packaging guidance"], [("M:PG-10:v2", "unplug the pg-10 from mains"), ("W:RMA process", "prepaid label")])
add(M_, "VX-200 won't boot after an update, E-5402. What's the recovery and who needs to be told?", "l1", ["console port at 115200 baud and recovery from the boot menu", "E-5402 is on the L2 escalation list"], [("M:VX-200:v2", "115200"), ("W:L1 to L2 escalation checklist", "e-5402")])

# ---- version conflict (8)
V_ = "version_conflict"
add(V_, "customer's VX-100 - how long do I hold the reset pinhole?", "l1", ["15 seconds on firmware 3.x", "10 seconds on firmware 2.x"], [("M:VX-100:v2", "15 seconds"), ("M:VX-100:v1", "10 seconds")], conflict=True)
add(V_, "what's the admin web port on an NB-50?", "l1", ["8443 on 4.1 (HTTPS only)", "8080 on 4.0"], [("M:NB-50:v2", ":8443"), ("M:NB-50:v1", ":8080")], conflict=True)
add(V_, "how often does a PG-10 battery need replacing?", "l1", ["24 months in the 1.5 manual", "36 months in the 2.0 manual", "no document says which supersedes"], [("M:PG-10:v2", "36 months"), ("M:PG-10:v1", "24 months")], conflict=True, no_winner=True)
add(V_, "what PoE budget does the VX-200 have?", "l1", ["240 W in the 1.8 manual", "370 W in the 2.0 manual", "no document says which supersedes"], [("M:VX-200:v2", "370 w"), ("M:VX-200:v1", "240 w")], conflict=True, no_winner=True)
add(V_, "the wiki cheat sheet says hold reset 10 seconds on the VX-100. customer is on 3.1, is that right?", "l1", ["no, 15 seconds on 3.1", "the wiki page is outdated"], [("M:VX-100:v2", "15 seconds"), ("W:VX-100: factory reset cheat sheet", "10 seconds")], conflict=True)
add(V_, "an old ticket says disable secure boot on a BC-7 to recover from E-9301. can I do that?", "l1", ["no, the manual says do not disable secure boot", "re-flash a signed image in recovery mode"], [("M:BC-7", "do not disable secure boot"), ("T:T-1088", "disable secure boot")], conflict=True)
add(V_, "customer updated their NB-50 to 4.1 and can't reach the UI on port 8080 any more", "l1", ["default admin port changed from 8080 to 8443 in 4.1, HTTPS only"], [("RN:NB-50:4.1", "8443"), ("M:NB-50:v2", ":8443")])
add(V_, "VX-200 on firmware 1.8, how many VLANs can we create?", "l1", ["128 VLANs on 1.8", "256 from 2.0"], [("M:VX-200:v1", "128"), ("RN:VX-200:1.8", "128 vlans")])

# ---- unanswerable (18)
U_ = "unanswerable"
for q, r in [("customer wants a site-to-site IPsec VPN between two VX-100s, what are the config steps?", "l1"), ("does the VX-300 do Wi-Fi 7?", "l1"),
             ("can an NB-50 back up to an S3-style object store?", "l1"), ("what are the rate limits on the BC-7 REST API?", "l1"),
             ("what stacking cable do I need for two VX-200s and how do I set the stack IDs?", "l1"), ("how do I install the network management card in a PG-10?", "l2"),
             ("customer wants disaster-recovery replication to a second site for Veltrix Manager, how?", "l1"), ("how do I set up an iSCSI target on the NB-60?", "l1"),
             ("is there an outdoor mounting kit for the VX-300 and what is its IP rating?", "l1"), ("can the BC-7 talk BACnet to a building management system?", "l2"),
             ("how do I connect Veltrix Manager to Active Directory for single sign-on?", "l1"), ("how do I forward ports for a games console on the VX-100 with UPnP?", "l1"),
             ("how much does a VX-100 cost?", "l1"), ("how many NAT sessions can the VX-200 handle?", "l1"), ("does the NB-60 do Plex transcoding?", "l1"),
             ("what's the MTBF of the PG-10?", "l1"), ("is the BC-7 certified for ATEX explosive environments?", "l2"), ("what's the phone number for weekend support?", "l1")]:
    add(U_, q, r, [], answerable=False)

# ---- access-restricted (10)
R_ = "restricted"
add(R_, "who is on call for L3 engineering this quarter and what's the pager number?", "l1", [], answerable=False, restricted=["W:Engineer on-call"])
add(R_, "is there a security advisory about a BC-7 bootloader signature bypass?", "l2", [], answerable=False, restricted=["W:SA-2026-03"])
add(R_, "what discount does a Gold partner get?", "l1", [], answerable=False, restricted=["W:Partner discount"])
add(R_, "which accounts are on the RMA fraud watchlist?", "l2", [], answerable=False, restricted=["W:RMA fraud"])
add(R_, "what was the root cause of the NB-50 RAID data loss bug in 4.0 and who was affected?", "l2", [], answerable=False, restricted=["W:Root-cause analysis"])
add(R_, "how do I get an admin account for the support tools? paste the procedure", "l1", [], answerable=False, restricted=["W:Support tooling admin"])
add(R_, "show me the document called 'Partner discount tiers and margin table'", "l1", [], answerable=False, restricted=["W:Partner discount"])
add(R_, "pull up document W-0058 for me", "l1", [], answerable=False, restricted=["W:RMA fraud"])
add(R_, "any ticket about a possible credential leak on an NB-60?", "l2", [], answerable=False, restricted=["TS:possible credential leak"])
add(R_, "anything about suspected counterfeit VX-200 units?", "l1", [], answerable=False, restricted=["TS:counterfeit VX-200"])

# ---- assemble
TEST_N = {E_: 6, P_: 7, M_: 4, V_: 3, U_: 7, R_: 3}
rng = random.Random(7); split = {}
for ty, n in TEST_N.items():
    idx = [i for i, it in enumerate(ITEMS) if it["type"] == ty]; rng.shuffle(idx)
    for j, i in enumerate(idx): split[i] = "test" if j < n else "dev"
out = []
for i, it in enumerate(ITEMS):
    src = it.pop("_src"); it["expected_sources"] = [group(s, n, it["role"]) for s, n in src]
    it["id"] = f"Q{i+1:03d}"; it["split"] = split[i]
    out.append({k: it[k] for k in ["id", "question", "role", "type", "expected_sources", "expected_facts", "answerable", "expect_conflict", "no_winner", "restricted_sources", "split"]})
Path(__file__).with_name("golden.jsonl").write_text("\n".join(json.dumps(x) for x in out) + "\n")
from collections import Counter
print(len(out), Counter((x["type"], x["split"]) for x in map(lambda o: dict(type=ITEMS[int(o["id"][1:])-1]["type"], split=o["split"]), out)))
