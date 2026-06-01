"""Quick triage smoke-test: post several message shapes through the API and
print the classification + priority + review decision for each.
Run with: .venv/Scripts/python.exe probe.py
"""
import json
import urllib.request


SAMPLES = [
    # name, text
    ("dirty toilets (implicit grievance, question form)",
     "Why are the toilets at Vadapalani always so dirty in the evening?"),
    ("AC not working in coach",
     "AC not working in coach 3 of the 10:20am train from Wimco Nagar to Airport, the whole journey was stuffy."),
    ("staff rudeness (question form)",
     "Why was the security guard at Tirumangalam shouting at my wife for carrying a tiffin?"),
    ("plain enquiry — should be General Enquiry",
     "What time does the last train leave Wimco Nagar on Sundays?"),
    ("spam — should be Spam",
     "Free iPhone giveaway click http://promo.example BUY NOW!!"),
    ("MTC bus — should be Unrelated Topic",
     "MTC bus 27B was 40 minutes late this morning, please do something."),
    ("safety: passenger fall",
     "The down escalator at Chennai Central stopped abruptly and my mother who is 68 lost her balance and bruised her knee."),
    ("phase 2 noise",
     "Phase 2 construction near Adyar signal is doing piling work past 11pm, my children cannot sleep."),
    ("Romanised Tamil + English code-mix",
     "Naan train la AC velai seyyala in coach 3 from Wimco Nagar to Airport. Full journey romba humid ah irundhuchu."),
    ("policy-sensitive draft trigger word 'refund' but should NOT trip on 'confirmed'",
     "Train delayed 25 minutes between Vadapalani and Ashok Nagar this morning, I confirmed it on the OCC display."),
]


def post(payload):
    req = urllib.request.Request(
        "http://127.0.0.1:8000/api/tickets",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())


def main():
    print(f"{'#':<3} {'category':<38} {'priority':<3} {'status':<22} {'review-reason'}")
    print("-" * 130)
    for i, (label, text) in enumerate(SAMPLES, 1):
        try:
            t = post({"customer_name": "Test", "customer_email": "test@example.com",
                      "channel": "web", "text": text})
        except Exception as e:
            print(f"{i:<3} ERROR {label}: {e}")
            continue
        cat = t.get("category") or f"(invalid: {t.get('invalid_reason')})"
        prio = t.get("priority") or "-"
        stat = t.get("status") or "-"
        rr = (t.get("review_reason") or "")[:70]
        print(f"{i:<3} {cat[:38]:<38} {prio:<3} {stat:<22} {rr}")
        print(f"    -> sample: {label}")
        # show urgency+impact+language for the row
        print(f"    -> lang={t.get('detected_language')} urgency={t.get('urgency')} impact={t.get('impact')}")
        print()


if __name__ == "__main__":
    main()
