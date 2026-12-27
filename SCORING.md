# How a reading is scored

These rules were written before the program that applies them. While it was built, four of them were sharpened (A6, A9, B2, C1). At that time nobody had scored a released transcript. The rules are frozen with a hash before that happens. After the freeze, a change to this file stops the program until the change is logged.

## Words

- **Quantity**: money, a percentage, or a number with a unit. Examples: "$8.28", "72 GB", "fifteen bar".
- **Kind**: what a unit measures. Bar and psi (pounds per square inch) are both pressure.
- **Reading**: one quantity in one transcript. One quantity in 22 systems gives 22 readings.
- **System in use**: the speech system whose transcript is taken. **Second system**: a system from another company that checks it.
- **Silent error**: the written quantity is wrong, but it is still a valid quantity of the same kind.
- **Visible error**: the quantity is missing, broken, or of another kind. A simple program can notice it.
- **Needless question**: a check asks the caller, but the quantity was right.

## A. What is read as a quantity

- **A1.** A number needs a unit. A number alone is not a quantity, and a missing unit is never guessed.
- **A2.** Spelling does not matter. "15 PSI", "fifteen pounds per square inch" and "15 P.S.I." are the same. So are "2.5", "2 point 5", "two and a half" and "2 1/2". The units and their spellings stand in `speechunits/units.toml`.
- **A3.** Parts that belong together are one quantity: "8 dollars and 28 cents", "5 feet 10 inches", "2 hours 30 minutes".
- **A4.** A range or a size is read as its single quantities, and they share the unit. "5 to 10 bar" is 5 bar and 10 bar. "12 by 18 inches" is 12 inches and 18 inches.
- **A5.** Some words have two normal meanings: "pounds" (weight or British money), "ounces" (weight or volume), "tons" (US or metric), "bps" (basis points or bits per second), and "twelve fifty dollars" (1,250 or 12.50). The reader keeps every normal meaning.
- **A6.** Two numbers side by side ("1 20 volts", "$1 25") and a comma as decimal mark ("1,50 dollars") are broken numbers. The reader marks the quantity as broken and keeps every way to read it: the number beside the unit alone, both joined as one number, and both joined with a decimal point.
- **A7.** "per hour" after an amount is read, but it counts only when the true quantity has it too.
- **A8.** Words such as "about", "under" and "plus or minus" are not scored.
- **A9.** A word that only looks like a unit is not one: "15 bars of", "15 bar stools", "10 in the drawing", "5 p.m.". A time (8:28), a date, a phone number, a version or a code is not a number.

## B. When two quantities are the same

- **B1. Same kind.** Each currency is a kind of its own: there is no fixed rate between two currencies, and a simple check sees the change. Each counted thing is a kind of its own, so pallets are not boxes. "Degrees" without a scale is a kind of its own.
- **B2. Same size.** The written quantity is converted to the unit of the true one. There are two rules, and `experiment.toml` names the one that counts:
  - `half_percent`, the rule we started with: the two are the same when the difference is at most 0.5% of the true quantity.
  - `every_digit`: when both are written in the same unit, every digit counts. A difference of at most 0.5% is allowed only after a conversion, because converted numbers are rounded.

  The choice is frozen with the other rules. The results always hold both. The difference between the rules matters. Of the 69 money amounts that are scored, 60 are above $198 and have cents. There an error in the cents alone is always below 0.5%, so `half_percent` calls "$4,310.60" for "$4,310.16" the same.
- **B3. Factor.** The written size divided by the true size. 3.3 means 3.3 times too much. 0.01 means 100 times too small. A lost minus sign gives a negative factor.

## C. The label

Every reading gets exactly one label.

| Label | When |
|---|---|
| Kept | The written quantity is the same as the true one |
| Silent error | A valid quantity of the same kind, with another size (rule B2) |
| Visible error | Everything else: nothing is written there, the unit is missing, the number is broken, or the kind or the currency is another one |

- **C1. Two meanings.** Kept, if one normal meaning is right. If none is right, the meaning nearest to the truth counts, so an error is never made bigger than it is. A word that stands on both sides has the same meaning on both sides: "2 tons" for "2.5 tons" is 0.8 times the true size, in US tons and in metric tons.
- **C2. Broken numbers.** Kept, if one way to join the number is right. If none is right, it is a visible error and never a silent one, because the odd form shows that something is wrong.
- **C3. Ranges and sizes.** Kept, if every part is kept. Visible, if one part is visible. If not, silent, with the factor that is farthest from 1.

## D. Which written quantity belongs to which true one

- **D1.** The transcript and the spoken text are aligned word by word. A whole quantity counts as one word. The order never changes, and runs of equal words come before single equal words.
- **D2.** One written quantity stands for one true quantity only.
- **D3.** The scorer never sees the name of the system.

## E. What is left out, and counted

- **E1.** Healthcare recordings are refused when the file is loaded: the domain `healthcare_admin` and the scenario `clinic_billing_call`. No dose is ever scored.
- **E2.** A true quantity is left out when the reader cannot read its written form or its spoken form, or when the two differ in size. This is decided from the true texts only, before any transcript is opened. If more than 5% are left out, the run stops, because the reader is not good enough.
- **E3.** A system with fewer than half of the quantities right is shown, but it is in no average and in no pair.
- **E4.** Each system counts once. When two copies hold the same system, the file of the main repository is used.

## F. The checks

- **F1.** A check decides from transcripts only. It never sees the true text, a label or a score.
- **F2.** A check matters where a simple program sees nothing wrong. So it is measured on the kept readings and on the silent errors. A visible error is noticed without it.
- **F3. Second system.** It asks when the second system wrote another quantity at the same place, or none. The place is found by aligning the two transcripts with each other, without the true text. "Another" follows part B.
- **F4. Risk list.** It asks when the written quantity has cents, a decimal point, or a number such as 13 or 30. In detail: 13 to 19, or 30, 40, 50, 60, 70, 80, 90, as the last two digits of a group of three (15; 250; 30,000), or as a number of hundreds (1,500). "Two and a half" and "3/8" count like a decimal point.
- **F5. Random.** It asks at random, as often as the check beside it. Its result is calculated, not drawn: it catches the same share of the silent errors as it asks about.
- **F6. The numbers of a check.** Caught: the silent errors it asks about, as a share of all silent errors. Needless questions: the kept readings it asks about, per 100 readings of the system in use. Price: needless questions for each silent error caught. A catch rate never stands without the needless questions.
- **F7. Verdict.** A check beats random when the whole interval of the difference is above zero. When the difference is zero or less, the check is reported as useless. In between, the verdict is "cannot tell".

## G. Averages and intervals

- **G1.** The company of a system is the maker of the model, not the service that hosts it.
- **G2.** Every ordered pair of systems from different companies counts once. The headline pools all these pairs: all caught silent errors, divided by all silent errors of the systems in use. The plain average of the pairs that have a silent error stands beside it.
- **G3.** The result for the main systems stands beside the result with the five extra ones. The headline uses all of them.
- **G4.** The ten best systems are the ten of the main folder with the highest share of right values, by the benchmark's own decisions for all value types. For their pairs the page gives counts and no percentages.
- **G5.** The headline interval resamples the speakers, 10,000 times, with a fixed seed. All systems hear the same recording, so their errors are not independent. The tables also give the interval that resamples the sentences (the recordings).
- **G6.** When every speaker gives the same answer (0% or 100%), resampling shows no spread. Then the Wilson interval for that number of speakers is given.

## H. The gate and the stop rules

- **H1. Gate after step 1.** Count the different quantities that have at least one silent error in the averaged systems. Do not count readings. 12 or more: go on. Fewer than 12: stop, record nothing, and keep a half-page private note.
- **H2. No finding.** If the second system does not beat random, or if the interval of the headline catch rate is wider than 50 points, the page has no finding and stays private.
- **H3. Repairs.** Every disagreement with the benchmark's own decision is read, and the reason is written down, before a check is computed. A mistake in the reader that is found this way may be repaired. The repair is logged, and the page gives the count before and after.
