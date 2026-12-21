"""Run with python reference/check_demo.py from the project root."""
from pathlib import Path
from engine import choose, parse_letter, offers, as_of, date
from pypdf import PdfReader

fixture = """The full course tuition is £18,000.
Your deposit of £3,000 has been paid.
Your first instalment due now is £5,000.
Cleared funds must reach the university by 15 January 2027.
Please use payment reference FR-2719."""
def run(case, quotes=offers, ok=True, destination=True, today=as_of):
    return choose(parse_letter(case, False),quotes,ok,destination,today,False)
tests = [
    ('Annual fee and deposit ignored',run(fixture),'C'),
    ('Earlier deadline changes the choice',run(fixture.replace('15 January','14 January')),'D'),
    ('No offer arrives in time',run(fixture.replace('15 January','13 January')),None),
    ('Conflicting dates require review',run(fixture+'\nPayment must be received by 22 January 2027.'),None),
    ('Missing reference requires review',run(fixture.rsplit('\n',1)[0]),None),
    ('Unverified recipient stops the flow',run(fixture,destination=False),None),
    ('No confirmation stops the flow',run(fixture,ok=False),None),
    ('Expired offers require fresh terms',run(fixture,today=date(2027,1,12)),None),
    ('Unknown net amount excludes C',run(fixture,[q if q[0]!='C' else ('C',q[1],None,q[3],q[4]) for q in offers]),'D'),
    ('A different instalment changes the choice',run(fixture.replace('£5,000','£4,975')),'A')
]
for title, actual, expected in tests:
    print('PASS' if actual == expected else 'FAIL', ' | ', title)
assert all(actual==expected for _, actual, expected in tests)

samples = Path(__file__).resolve().parents[1] / "samples"
extracted = PdfReader(str(samples / 'Fee_Letter.pdf')).pages[0].extract_text()
assert run(extracted) == 'C'
assert run(extracted.replace('15 January', '14 January')) == 'D'
assert run(extracted.replace('15 January', '13 January')) is None
assert run((samples/'Conflicting_deadlines.txt').read_text(encoding='utf-8')) is None
print("PASS | PDF and text fixtures, including both deadline changes")
