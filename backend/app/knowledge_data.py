"""Seed data for the Knowledge Agent.

Two sources:
- FRESHDESK_HISTORY: prior resolved complaint tickets with the actual resolution sent
  to the customer. Primary source for Agent 6.
- POLICY_DOCS: Chennai Metro Rail Limited (CMRL) policy snippets used as fallback
  when no historical ticket is a strong match.
"""

FRESHDESK_HISTORY: list[dict] = [
    {
        "id": "FD-10231",
        "title": "Token vending machine ate Rs.50 without dispensing token at Alandur",
        "category": "Ticketing / TVM",
        "department": "Station Operations",
        "tags": ["TVM", "refund", "token", "money stuck"],
        "complaint": (
            "I inserted a 50 rupee note at the token vending machine at Alandur station "
            "around 9am. The machine took the note but did not dispense the token and no "
            "refund came out. I had to buy another token at the counter."
        ),
        "resolution": (
            "Dear passenger, we sincerely regret the inconvenience caused at Alandur TVM. "
            "Our station controller has verified the TVM cash audit log for the time slot you "
            "mentioned and confirmed an excess of Rs.50. A refund has been processed via the "
            "original payment mode / in-station cash counter against complaint reference "
            "{ticket_id}. Please collect it from the Customer Care booth at Alandur on any "
            "working day between 09:00 and 18:00 with a valid photo ID, or share your UPI ID "
            "for direct transfer."
        ),
    },
    {
        "id": "FD-10288",
        "title": "Smart card top-up not reflecting after UPI payment",
        "category": "Ticketing / Smart Card",
        "department": "Revenue & AFC",
        "tags": ["smart card", "top up", "UPI", "balance"],
        "complaint": (
            "I topped up my Chennai Metro travel card via UPI last evening for Rs.500. "
            "Money was debited from my account but the card balance is still the same."
        ),
        "resolution": (
            "Thank you for writing in. UPI top-ups that do not reflect within 30 minutes are "
            "auto-reconciled by our AFC system within 24 working hours. If the balance is "
            "still not updated, the amount is refunded to the source UPI account within 5-7 "
            "working days as per NPCI guidelines. Please share the UPI transaction reference "
            "(UTR) so we can fast-track reconciliation. Reference: {ticket_id}."
        ),
    },
    {
        "id": "FD-10355",
        "title": "Escalator stopped suddenly at Chennai Central, elderly passenger fell",
        "category": "Safety / Vertical Transport",
        "department": "Station Operations - Safety",
        "tags": ["escalator", "safety", "injury", "elderly"],
        "complaint": (
            "The down escalator at Chennai Central metro stopped abruptly around 6pm and my "
            "mother who is 68 lost her balance. Thankfully a co-passenger caught her but she "
            "has bruised her knee. This is dangerous."
        ),
        "resolution": (
            "We are extremely sorry to hear about the incident involving your mother and wish "
            "her a quick recovery. The escalator has been taken out of service and our O&M "
            "vendor has been instructed for an emergency inspection and root-cause report "
            "within 24 hours. CCTV footage of the time slot has been preserved. CMRL will "
            "cover documented medical expenses as per our passenger assistance policy. Our "
            "Safety Officer will call you within 4 hours on the registered number."
        ),
    },
    {
        "id": "FD-10412",
        "title": "Lift out of service at AG-DMS for three days",
        "category": "Accessibility / Vertical Transport",
        "department": "Station Operations",
        "tags": ["lift", "elevator", "accessibility", "wheelchair"],
        "complaint": (
            "The lift on the southern entry of AG-DMS station has been out of service for "
            "three days. I use a wheelchair and have no way to reach the concourse."
        ),
        "resolution": (
            "We deeply regret the inconvenience. The lift at AG-DMS south entry was under "
            "preventive maintenance with a delayed spare. As an immediate measure, CMRL is "
            "providing free staff-assisted transfer using the staff lift on the northern "
            "entry - please contact the station controller on arrival. The lift will be "
            "restored within 48 hours; an SMS update will be sent to your registered number."
        ),
    },
    {
        "id": "FD-10489",
        "title": "Train delayed 25 minutes between Vadapalani and Ashok Nagar",
        "category": "Train Operations",
        "department": "Operations Control Centre",
        "tags": ["delay", "train", "OCC", "schedule"],
        "complaint": (
            "Train from Vadapalani towards Wimco Nagar was held up for 25 minutes between "
            "Vadapalani and Ashok Nagar around 8.45am. I was late for an interview."
        ),
        "resolution": (
            "We are sorry for the delay you experienced. OCC logs show a signalling fault on "
            "the up-line between Vadapalani and Ashok Nagar at 08:43, restored at 09:09. As "
            "per our service-deficiency policy, if your single-journey QR ticket was used on "
            "that run, we can issue a complimentary one-way travel pass. Kindly share the QR "
            "code or transaction ID. Reference: {ticket_id}."
        ),
    },
    {
        "id": "FD-10544",
        "title": "Lost wallet on platform at Egmore",
        "category": "Lost & Found",
        "department": "Station Operations",
        "tags": ["lost and found", "wallet", "Egmore"],
        "complaint": (
            "I left my black wallet on the platform 2 bench at Egmore station yesterday around "
            "7.30pm. It has my Aadhaar card and around Rs.2000."
        ),
        "resolution": (
            "Our Lost & Found register at Egmore has been checked for the time window you "
            "mentioned. Found items are held at the originating station for 48 hours and then "
            "moved to the central Lost & Found at Koyambedu Admin Building. Please carry a "
            "government photo ID and the complaint reference {ticket_id}. If not recovered "
            "within 7 days, an FIR can be initiated at the nearest railway police booth."
        ),
    },
    {
        "id": "FD-10602",
        "title": "Rude behaviour by security staff at Tirumangalam frisking gate",
        "category": "Customer Service / Security Conduct",
        "department": "Security (CISF / Contract)",
        "tags": ["security", "behaviour", "frisking", "complaint"],
        "complaint": (
            "A male security staff at the women's frisking lane at Tirumangalam was very rude "
            "and shouted at my wife for carrying a small steel tiffin. This is unacceptable."
        ),
        "resolution": (
            "We sincerely apologise for the experience. CMRL has a zero-tolerance policy on "
            "discourteous conduct by security staff. CCTV of Tirumangalam frisking gate for "
            "the time window will be reviewed by the Station Manager and a written warning / "
            "counselling will be issued to the staff in question. The action-taken report "
            "will be shared with you within 7 working days under reference {ticket_id}."
        ),
    },
    {
        "id": "FD-10677",
        "title": "AC not working in coach 3 of train towards Airport",
        "category": "Train Operations / Rolling Stock",
        "department": "Rolling Stock - Maintenance",
        "tags": ["AC", "coach", "rolling stock", "comfort"],
        "complaint": (
            "AC in coach 3 of the 10.20am train from Wimco Nagar to Airport was not cooling. "
            "It was very stuffy and humid for the full 50 minute journey."
        ),
        "resolution": (
            "We regret the discomfort. The trainset on the 10:20 service has been identified "
            "from OCC records and the coach 3 HVAC unit will be inspected at Koyambedu depot "
            "tonight. Preventive maintenance schedules will be reviewed by Rolling Stock. "
            "Thank you for the specific run details which help us act quickly."
        ),
    },
    {
        "id": "FD-10723",
        "title": "QR ticket not scanning at AFC gate, had to buy second ticket",
        "category": "Ticketing / AFC",
        "department": "Revenue & AFC",
        "tags": ["QR", "AFC", "gate", "double charge"],
        "complaint": (
            "I bought a QR ticket on the Chennai Metro app from Thirumangalam to Central. The "
            "gate at Thirumangalam did not accept it so I bought another QR ticket. Now I have "
            "been charged twice."
        ),
        "resolution": (
            "Apologies for the trouble. The unused QR ticket (transaction ID required) will "
            "be cancelled and refunded to the original payment mode within 5-7 working days. "
            "If you would like instant credit, we can issue equivalent value as a travel wallet "
            "top-up. Please confirm your preference."
        ),
    },
    {
        "id": "FD-10781",
        "title": "Water leakage on staircase at Saidapet station during rain",
        "category": "Civil / Station Maintenance",
        "department": "Station Maintenance",
        "tags": ["leakage", "rain", "staircase", "slippery"],
        "complaint": (
            "Heavy water leakage on the staircase at entry A of Saidapet during this morning's "
            "rain. The steps were extremely slippery and unsafe."
        ),
        "resolution": (
            "Thank you for the alert. Anti-skid mats and warning signage have been placed at "
            "Saidapet entry A staircase as an immediate measure. The civil maintenance team "
            "has been raised a work order to seal the leakage point. Estimated permanent fix: "
            "within 7 working days subject to weather."
        ),
    },
    {
        "id": "FD-10844",
        "title": "Feeder bus from Koyambedu metro to CMBT not running on schedule",
        "category": "Multi-modal / Feeder Bus",
        "department": "Multi-modal Integration",
        "tags": ["feeder bus", "last mile", "Koyambedu"],
        "complaint": (
            "The metro feeder bus from Koyambedu metro to CMBT bus terminus has not been "
            "running on schedule for the past week. I have been waiting 20-25 minutes daily."
        ),
        "resolution": (
            "We acknowledge the irregularity in the Koyambedu metro - CMBT feeder service. "
            "The operator has been issued a deficiency notice and revised frequency (every 8 "
            "minutes peak / 15 minutes off-peak) is enforced from tomorrow. Real-time feeder "
            "bus tracking is being rolled out on the Chennai Metro app."
        ),
    },
    {
        "id": "FD-10912",
        "title": "Phase 2 construction noise at night near Adyar",
        "category": "Construction / Community",
        "department": "Phase 2 Project",
        "tags": ["construction", "noise", "Phase 2", "night work"],
        "complaint": (
            "The Phase 2 construction site near Adyar signal is doing piling work past 11pm. "
            "My children cannot sleep. Is night work even allowed?"
        ),
        "resolution": (
            "We are sorry for the disturbance. Night work for piling is permitted under TNPCB "
            "norms only with prior intimation and noise-attenuated equipment. The Phase 2 "
            "contractor at the Adyar site has been instructed to (a) stop piling between 22:00 "
            "and 06:00 and (b) deploy noise barriers. CMRL Phase 2 community liaison officer "
            "will share a compliance update within 5 working days."
        ),
    },
]


POLICY_DOCS: list[dict] = [
    {
        "id": "POL-REFUND-01",
        "title": "Refund policy for failed AFC / TVM / QR transactions",
        "category": "Revenue & AFC",
        "body": (
            "Failed AFC transactions where the gate did not open after a valid QR / smart "
            "card tap are eligible for full refund. Auto-reconciliation runs every 24 hours. "
            "Manual claims must be raised within 30 days with transaction ID. Refunds to the "
            "original payment mode are processed within 5-7 working days. Cash refunds for "
            "TVM stuck-note cases are paid against an in-station audit confirmation."
        ),
    },
    {
        "id": "POL-SLA-01",
        "title": "SLA matrix for complaint priorities",
        "category": "Customer Care",
        "body": (
            "P1 (Critical): first response within 1 hour, resolution within 4 hours. P2 "
            "(High): first response within 4 hours, resolution within 24 hours. P3 (Medium): "
            "first response within 24 hours, resolution within 3 working days. P4 (Low): "
            "first response within 3 working days, resolution within 7 working days. Safety "
            "incidents are always P1 irrespective of customer language."
        ),
    },
    {
        "id": "POL-SAFETY-01",
        "title": "Passenger safety incident handling",
        "category": "Safety",
        "body": (
            "Any complaint involving injury, fall, fire, smoke, electrical fault, or "
            "evacuation must be escalated to the Station Safety Officer immediately. CCTV of "
            "the time window must be preserved for at least 90 days. Documented medical "
            "expenses are reimbursable under CMRL passenger assistance policy on production "
            "of original bills and station controller's incident report."
        ),
    },
    {
        "id": "POL-LOSTFOUND-01",
        "title": "Lost and Found procedure",
        "category": "Customer Care",
        "body": (
            "Items found inside the paid area are deposited at the originating station Lost "
            "and Found register for 48 hours, then moved to the central Lost and Found office "
            "at Koyambedu Admin Building. Passengers must present a valid government photo ID "
            "and complaint reference to claim. Unclaimed valuables after 90 days are handed "
            "to the railway police."
        ),
    },
    {
        "id": "POL-ACCESS-01",
        "title": "Accessibility commitments",
        "category": "Accessibility",
        "body": (
            "Every CMRL station has at least one operational lift and tactile path from entry "
            "to platform. If a lift is out of service for more than 4 hours, station staff "
            "must provide assisted transfer via the staff lift on request. Wheelchair users, "
            "visually impaired passengers and senior citizens may pre-book assistance via the "
            "Chennai Metro app."
        ),
    },
    {
        "id": "POL-CONDUCT-01",
        "title": "Staff conduct and grievance redressal",
        "category": "HR / Vendor Management",
        "body": (
            "Discourteous behaviour by CMRL staff or contracted security / housekeeping "
            "personnel is subject to formal action including counselling, warning, and "
            "removal from CMRL premises for repeat offenders. CCTV review and statement of "
            "the on-duty Station Manager are mandatory inputs. An action-taken report must "
            "be shared with the complainant within 7 working days."
        ),
    },
    {
        "id": "POL-DELAY-01",
        "title": "Service deficiency compensation",
        "category": "Operations",
        "body": (
            "For confirmed train delays exceeding 20 minutes attributable to CMRL (excluding "
            "force majeure), affected single-journey passengers may claim a complimentary "
            "one-way travel pass on submission of the QR ticket or transaction ID. Smart-card "
            "passengers receive equivalent travel-value credit."
        ),
    },
    {
        "id": "POL-NODAL-01",
        "title": "Nodal officer assignment",
        "category": "Customer Care",
        "body": (
            "Each complaint category has a designated nodal officer with named backup. "
            "Ticketing and AFC issues route to Revenue & AFC nodal officer. Train / OCC "
            "issues route to Operations nodal officer. Safety and vertical transport issues "
            "route to Station Operations - Safety nodal officer. Lost and Found, conduct and "
            "general queries route to Customer Care nodal officer."
        ),
    },
    {
        "id": "POL-CONSTRUCTION-01",
        "title": "Construction community impact",
        "category": "Phase 2 Project",
        "body": (
            "Night-time construction activity is permitted only with TNPCB clearance and "
            "noise-attenuated equipment. Piling and heavy machinery operations between 22:00 "
            "and 06:00 are restricted in residential zones. Community grievances are handled "
            "by the Phase 2 community liaison officer with a 5-working-day response SLA."
        ),
    },
    {
        "id": "POL-MULTIMODAL-01",
        "title": "Feeder bus and last-mile integration",
        "category": "Multi-modal Integration",
        "body": (
            "Feeder bus service deficiencies must be reported by CMRL to the operating "
            "vendor under the contract's deficiency clause. Repeated violations attract "
            "penalties. Real-time tracking of feeder buses is integrated into the Chennai "
            "Metro app."
        ),
    },
]


NODAL_OFFICERS: dict[str, dict] = {
    "Revenue & AFC": {
        "name": "Mr. R. Karthik",
        "email": "nodal.afc@chennaimetro.example",
        "domain": "Automatic Fare Collection, QR ticketing, smart cards, refunds",
    },
    "Station Operations": {
        "name": "Ms. S. Lakshmi",
        "email": "nodal.stationops@chennaimetro.example",
        "domain": "Station Controller operations, lifts, escalators, lost and found",
    },
    "Station Operations - Safety": {
        "name": "Mr. V. Murugan",
        "email": "nodal.safety@chennaimetro.example",
        "domain": "Passenger safety incidents, escalator/lift incidents, evacuation",
    },
    "Operations Control Centre": {
        "name": "Mr. A. Prakash",
        "email": "nodal.occ@chennaimetro.example",
        "domain": "Train running, signalling, schedule deviations",
    },
    "Rolling Stock - Maintenance": {
        "name": "Mr. K. Shankar",
        "email": "nodal.rollingstock@chennaimetro.example",
        "domain": "Train HVAC, doors, traction, interior maintenance",
    },
    "Station Maintenance": {
        "name": "Ms. P. Anitha",
        "email": "nodal.civil@chennaimetro.example",
        "domain": "Civil maintenance, leakages, signage, station fabric",
    },
    "Security (CISF / Contract)": {
        "name": "Mr. D. Selvan",
        "email": "nodal.security@chennaimetro.example",
        "domain": "Frisking, security staff conduct, CISF coordination",
    },
    "Multi-modal Integration": {
        "name": "Ms. R. Divya",
        "email": "nodal.multimodal@chennaimetro.example",
        "domain": "Feeder buses, auto stand, last-mile partners",
    },
    "Phase 2 Project": {
        "name": "Mr. N. Ravi",
        "email": "nodal.phase2@chennaimetro.example",
        "domain": "Phase 2 construction, community liaison, contractor compliance",
    },
    "Customer Care": {
        "name": "Ms. J. Bhavani",
        "email": "nodal.customercare@chennaimetro.example",
        "domain": "General queries, default routing, escalations",
    },
}
