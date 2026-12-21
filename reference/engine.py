"""FeeRoute baseline logic from the supplied demo notebook. Synthetic data only."""
import re
from datetime import datetime, date
from collections import defaultdict
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

examples = {
  'annual': [
    'Annual tuition fee £20,000', 'The annual course fee is £15,500',
    'Tuition for the whole academic year £12,000', 'Total programme cost £30,000',
    'Your tuition fees for this academic year amount to £17,000',
    'Full course tuition £9,500', 'Total fees for the year £20,000',
    'Tuition fees for the entire programme £18,500'],
  'paid': [
    'We received your deposit of £2,500', 'Your tuition deposit of £1,000 has been credited',
    'Deposit paid £4,000', 'Amount already paid £3,000', 'Payments received to date £1,000',
    'A deposit of £1,500 was deducted', 'We have credited your advance payment of £4,500',
    'An initial deposit of £3,500 has been paid'],
  'due': [
    'The first instalment is £4,000', 'Balance due now £5,100',
    'Amount payable now £3,000', 'Your next tuition instalment is £6,500',
    'Pay the first instalment of £2,000', 'This instalment requires a payment of £3,700',
    'Please pay £3,500 now', 'Tuition instalment due now £6,000',
    'For this instalment please transfer £4,500', 'Your current payment due is £6,000'],
  'deadline': [
    'Cleared funds must reach our account by 28 February 2027',
    'Payment must be received by 1 May 2027', 'Receipt deadline 20 December 2026',
    'The university must receive the funds by 7 January 2027',
    'We must receive your payment by 18 March 2027',
    'Latest date for receipt of cleared funds 8 April 2027',
    'Credit our account no later than 2 June 2027', 'Funds must arrive by 12 July 2027'],
  'reference': [
    'Use payment reference AB-1111', 'Your transfer reference is CT-1122',
    'Quote student number ST-3456', 'Reference for this payment TU-4010',
    'Student ID ST-1101', 'Please include reference PY-9000',
    'Include your student reference ST-6457 on the transfer', 'Payment reference IN-0103'],
  'other': [
    'Course begins on 9 September 2027', 'Letter issued 5 November 2026',
    'The accommodation fee is £3,400', 'Scholarship award £6,000',
    'Your enrolment appointment is 9 January 2027', 'This letter is for your records',
    'Please complete registration by 13 April 2027', 'A late fee of £120 may apply',
    'The new term begins 1 April 2027', 'Application submitted on 25 May 2027']
}
amount_pattern = r'(?:£|GBP)\s*([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?![0-9,]|\.\d)'
date_pattern = r'\b(\d{1,2}\s+[A-Za-z]+\s+\d{4})\b'
ref_pattern = r'\b([A-Z]{2}-\d{4})\b'
def masked(s):
    for pat, word in [(ref_pattern,' IDVALUE '),(amount_pattern,' VALUE '),(date_pattern,' DATEVALUE ')]:
        s = re.sub(pat, word, s, flags=re.I)
    return ' '.join(s.lower().split())

training = [(masked(line), label) for label, items in examples.items() for line in items]
features = FeatureUnion([
    ('words', TfidfVectorizer(ngram_range=(1,2), sublinear_tf=True)),
    ('letters', TfidfVectorizer(analyzer='char_wb', ngram_range=(3,5), sublinear_tf=True))
])
model = Pipeline([('features', features), ('svm', LinearSVC(C=2.0,random_state=7))])
text, labels = zip(*training)
model.fit(text, labels)
train_matrix = features.transform(text)


def parse_letter(letter, verbose=True):
    required = {'due':amount_pattern, 'deadline':date_pattern, 'reference':ref_pattern}
    fields = defaultdict(list)
    problems = []
    lines = [s.strip() for s in letter.splitlines() if s.strip()]
    for line in lines:
        # Headings, salutations and signatures often contain familiar words.
        # Keep exception warnings even if a line has no digits. A missing value
        # for a required field still prevents the whole letter from passing.
        if re.search(r'\b(cancelled|ignore|superseded|revised|not|unless|disputed|void)\b',line,re.I):
            problems.append('Exception wording requires a human check.')
        if not re.search(r'\d', line):
            if re.search(r'\b(deadline|instalment|receipt date|payment reference|due now)\b',line,re.I):
                problems.append('A payment instruction has no readable value.')
            continue
        norm = masked(line)
        scores = model.decision_function([norm])[0]
        label = model.classes_[scores.argmax()]
        margin = sorted(scores)[-1] - sorted(scores)[-2]
        similarity = (features.transform([norm]) @ train_matrix.T).max() / 2
        if verbose:
            print(f'{label.upper():10}  {line}')
        if label in required:
            values = re.findall(required[label], line, re.I)
            if len(values)!=1 or margin < .30 or similarity < .28:
                problems.append('Check the source line for '+label+'.')
            else:
                fields[label].append(values[0])
        if any(re.search(p, line, re.I) for p in required.values()) and margin < .20:
            problems.append('A line with a potential payment detail is ambiguous.')
    for label in required:
        if len(fields[label])!=1:
            problems.append('Expected exactly one '+label+' field.')
    if not problems:
        try:
            due = int(fields['due'][0].replace(',',''))
            deadline = datetime.strptime(fields['deadline'][0],'%d %B %Y').date()
            if due <= 0: raise ValueError
        except ValueError:
            problems.append('Invalid date or amount.')
    if problems:
        if verbose: print('REVIEW | '+' '.join(dict.fromkeys(problems)))
        return None
    return due, deadline, fields['reference'][0].upper()

letter = """Annual tuition for the academic year is £18,000.
We have credited your tuition deposit of £3,000.
Your first instalment due now is £5,000.
Cleared funds must reach the university by 15 January 2027.
Please use payment reference FR-2719."""


confirmed = True  # Test fixture only. The website must require confirmation.
verified_destination = True  # Simulated, not a bank verification.
as_of = date(2027,1,11)
# Quote ID, rupees debited, net GBP credited, expected date of credit, valid through
offers = [
    ('A',580000,4975,date(2027,1,14),date(2027,1,11)),
    ('B',581000,5000,date(2027,1,18),date(2027,1,11)),
    ('C',583000,5000,date(2027,1,15),date(2027,1,11)),
    ('D',589000,5000,date(2027,1,14),date(2027,1,11)),
]
def choose(facts, quotes, confirmed, verified_destination, today=as_of, verbose=True):
    def say(msg):
        if verbose: print(msg)
    if not facts or not confirmed or not verified_destination:
        say('REVIEW | Check the letter, confirmation and official payment destination.')
        return None
    due, deadline, ref = facts
    eligible = []
    for name, price, net, eta, expiry in quotes:
        if any(val is None for val in (price,net,eta,expiry)) or price<=0:
            reason = 'Unconfirmed terms'
        elif expiry < today or eta < today:
            reason = 'Stale quote'
        elif net < due:
            reason = f'£{due-net:,} short'
        elif net > due:
            reason = 'Overpayment'
        elif eta > deadline:
            reason = 'Late'
        else:
            reason = 'Eligible'
            eligible.append((price,name,eta))
        say(f'{name}  |  INR {price:,}  |  net £{net:,}  |  {eta:%d %b}  |  {reason}'
            if None not in (price,net,eta) else f'{name}  |  {reason}')
    if not eligible:
        say('STOP | No matching offer. Request fresh terms from the bank.')
        return None
    price, name, eta = min(eligible)
    say(f'\nLowest eligible quote: {name}, INR {price:,}. Expected receipt {eta:%d %b}.')
    say(f'Check reference {ref} and final terms with the authorised bank.')
    return name



if __name__ == "__main__":
    facts = parse_letter(letter)
    choose(facts, offers, confirmed, verified_destination)
