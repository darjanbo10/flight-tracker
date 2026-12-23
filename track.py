import datetime, json, os, sys, urllib.parse, urllib.request

cfg = json.load(open("config.json"))
try:
    history = json.load(open("history.json"))
except FileNotFoundError:
    history = []

def notify(text):
    req = urllib.request.Request("https://ntfy.sh/" + os.environ["NTFY_TOPIC"].strip(),
                                 data=text.encode(), headers={"Title": "Flight tracker"})
    urllib.request.urlopen(req, timeout=30)

now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes")
drops, summary, failed = [], [], []
for code, city in cfg["destinations"].items():
    for back in cfg["returns"]:
        label = f"{city}, {cfg['depart']} to {back}"
        query = dict(engine="google_flights", departure_id=cfg["from"], arrival_id=code,
                     outbound_date=cfg["depart"], return_date=back, adults=cfg["adults"],
                     currency="CAD", gl="ca", hl="en", api_key=os.environ["SERPAPI_KEY"].strip())
        try:
            url = "https://serpapi.com/search.json?" + urllib.parse.urlencode(query)
            data = json.load(urllib.request.urlopen(url, timeout=90))
            flights = data.get("best_flights", []) + data.get("other_flights", [])
            best = min((f for f in flights if "price" in f), key=lambda f: f["price"])
        except Exception as e:
            failed.append(label)
            print("No result for", label, type(e).__name__)
            continue
        old = [r for r in history if (r["code"], r["depart"], r["back"]) == (code, cfg["depart"], back)]
        price = best["price"]
        if old and old[-1]["price"] - price >= cfg["alert_drop"]:
            drops.append(f"{label}: ${price} CAD (was ${old[-1]['price']})")
        summary.append(f"{label}: ${price} CAD")
        history.append(dict(
            checked=now, code=code, city=city, depart=cfg["depart"], back=back, price=price,
            airline=", ".join(dict.fromkeys(s.get("airline", "?") for s in best.get("flights", []))),
            stops=len(best.get("layovers", [])), minutes=best.get("total_duration"),
            link=data.get("search_metadata", {}).get("google_flights_url", "")))

cutoff = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=60)).isoformat()
json.dump([r for r in history if r["checked"] >= cutoff], open("history.json", "w"), indent=1)

if drops:
    notify("Price drop!\n" + "\n".join(drops))
elif os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
    notify("Test run\n" + "\n".join(summary or ["No prices found. Check the run log."]))
if failed:
    sys.exit(f"{len(failed)} searches returned no result")
