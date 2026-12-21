# FeeRoute recording script

Rehearse once with the service running on localhost. Use a 1366 × 768 browser window, start on Letter, and show the pointer when selecting evidence. Approximate running time is 80 seconds.

| Time | On screen | Narration |
| --- | --- | --- |
| 0–10 s | Open the sample. Point to the £5,000 instalment. | “The cheapest quote leaves this university £25 short. A family in India needs to get the full £5,000 to the UK by Friday. Which offer works?” |
| 10–23 s | Click **Analyse sample**. Select the instalment and receipt deadline in Decision details. | “FeeRoute reads the letter with a locally trained text classifier. Each extracted field points back to its sentence. The £18,000 tuition and the deposit are context. The current bill is £5,000.” |
| 23–39 s | Show the simulated beneficiary match, confirm the details, then click **Compare offers**. | “We check a separate synthetic beneficiary record and ask the family to confirm. A delivers too little. B is three days late. C meets both conditions for ₹5,83,000, ₹6,000 below D.” |
| 39–50 s | Open **Family summary**, switch its explanation to Hindi, then open **Preview bank handoff**. | “The family can read or print the decision in Hindi. The authorised bank handles final terms, KYC, declarations and the transfer.” |
| 50–65 s | Return to Compare. Pick **Try another scenario → Thursday**. Analyse, confirm and compare again. | “Move the deadline to Thursday. Now only D qualifies. There’s no second eligible offer to compare savings against.” |
| 65–74 s | Repeat with **Wednesday**. Show the stop message. | “By Wednesday, none qualify. The family needs updated terms from the bank.” |
| 74–84 s | Select **Private comparison**. | “The separate CoFHE contract compiles. This browser has no live encrypted comparison. All quotes are synthetic, and no payment was made.” |

The supplied PDF can replace the preloaded letter. Choose Upload demo PDF, select `samples/Fee_Letter.pdf`, then analyse its extracted text. Reset restores the original exercise.

