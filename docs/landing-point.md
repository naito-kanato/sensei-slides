# The landing point of an explanation

[日本語](landing-point.ja.md)

The **landing point** of an explanation is where a listener feels "I get it" and stops asking "why?".
It depends not only on **how much** the listener knows, but on **what they will do after listening**. For experts this is set mostly by their field and role; for lay listeners, by their purpose.

Three listeners who all "know the topic well" can still stop at different places:

- A particle theorist keeps asking "why" down to the underlying principles.
- An electrical engineer is satisfied once the device is an equivalent circuit of R, L and C; the physics below that only needs a picture.
- A manager stops once the cost and the schedule are clear.

Two beginners can differ in the same way: someone learning for its own sake wants the mechanism to connect in everyday pictures, while someone sizing it up as an investment wants to know who earns what, and when.

sensei-slides calls the premises a listener has to supply on their own the **inference distance**, and closes those gaps before the slides are built ([README, principle 1](../README.md#design-principles)).
Inference distance can be restated as **the distance from what the listener knows now to their landing point**.

## Three parts

| Part | Question | Example (electrical engineer) |
|---|---|---|
| **Floor** | Where does "why" stop? | The R, L and C of an equivalent circuit (the physics below only needs a picture) |
| **Direction** | Which way does "why" go? | Toward elements one can adjust |
| **Currency** | What form of evidence feels certain? | Measured characteristics and design margins |

## Differences by field and role (examples)

The direction of "why" splits roughly by field and role. The table below is a working proposal built from the literature and from papers in each field. It has not been measured with listeners.

| Listener | Direction | Currency of certainty |
|---|---|---|
| Particle theory | Down to deeper principles (smaller scales, unification) | Theoretical consistency, precise agreement |
| Condensed-matter theory, statistical physics | Organizing principles and universality at the same level | Universality, why details do not matter |
| Experimental physics | Ruling out other explanations and backgrounds | Controls, error bars, statistical significance |
| Engineers (electrical, mechanical, control…) | Elements one can adjust | Measured characteristics, standards, margins |
| Chemistry | Models and mechanisms | Qualitative models, reaction pathways |
| Clinical medicine (treatment) | Trial outcomes | Controlled trials |
| Clinical medicine (diagnosis) | Models and mechanisms | Pathophysiology |
| Mathematics | Explanatory proofs and ideas | Proof |
| Legal, IP | Norms and standards of proof | Statutes, case law, burden of proof |
| Management, sales, planning | Money, deadlines, customers | Cost, schedule, people and spoken information |

Fields can split internally. Physics goes "toward principles", but particle theory goes down, condensed-matter and statistical physics go to same-level organizing principles, and experiments go toward ruling out other explanations.
In engineering, people who use a technology stop at the elements they can adjust, while people who build it go down to the physics of those elements.

## Lay listeners: differences by purpose (examples)

| Purpose | Floor (where it stops) | Direction | Currency of certainty |
|---|---|---|---|
| Learning (general interest, students) | The mechanism connects in everyday pictures | Toward the mechanism | Analogies, familiar examples, simple numbers |
| Getting the gist (news, conversation) | A one-line takeaway | Toward their own life | Familiar examples, trusted voices |
| As an investment | Who earns how much, and when | Toward money, timing, risk | Market size, revenue, competitors, timing |
| Using or choosing (consumers, patients) | What they should do | Toward options and outcomes | Comparisons, cost, safety |
| Explaining to others (parents, teachers) | Being able to say it in their own words | Toward analogies | Examples the other person will follow |
| Deciding as a society (voters) | The balance of gains and losses | Toward effects on society | Costs and benefits, who pays |

Experts and lay listeners alike land where they can do what they came for.

## Kinds of gaps

With a landing point in place, the places where a listener gets stuck fall into four kinds:

- **Short**: the reason does not reach the listener's floor (the most common gap).
- **Overshoot**: the slide explains reasons far below the floor. This listener did not ask for them, and the main line gets harder to see.
- **Wrong direction**: the reason goes in a direction the listener does not use, such as giving an engineer only the principle, with no consequence for the elements they can adjust.
- **Currency mismatch**: the same word or number means a different level of certainty in the listener's field ("significant", "proven", "reproduced").

## How the skill uses it

- The plan (for courses, each lecture's design memo) can carry one optional line, `listener's landing point: floor = … / direction = … / currency = …`. It is written only when the listener's field, role or purpose is known, and it is passed on as a picture of the listener, not as a rule.
- The **design agent** takes the reason for each slide's conclusion down to the floor, and picks evidence in the listener's currency.
- The **inference-distance agent** does not count "why" questions below the floor as gaps, and looks for wrong-direction and currency-mismatch gaps.

## How it was found

This idea was not taken from the literature. While building slides, we noticed that listeners with the same depth of knowledge were satisfied at different places depending on their field. Only afterwards did we find the same idea in the literature:

- Where a mechanistic explanation bottoms out is relative to the goals of the field ("Bottoming out is relative", Machamer, Darden & Craver 2000).
- Speakers tailor what they say to the knowledge they share with listeners (common ground), and part of that common ground comes from the communities the listeners belong to (Clark 1996).
- Physicists and engineers accepted the same equivalent circuit for different reasons (trading zones, Galison 1997).
- Academic fields split roughly along two axes, pure/applied and hard/soft (Biglan 1973).

## Cautions

- **Satisfaction is not need.** Listeners outside a field are more easily satisfied by explanations padded with irrelevant lower-level information, and expertise protects only inside one's own field (Hopkins, Weisberg & Taylor 2016, 2019). Read the landing point as "where the listener can make their next decision", not "where the listener feels pleased".
- The field table is a proposal. It has not been tested with listeners.

## References

- Biglan, A. (1973). The characteristics of subject matter in different academic areas. *Journal of Applied Psychology*, 57(3), 195–203.
- Clark, H. H. (1996). *Using Language*. Cambridge University Press.
- Galison, P. (1997). *Image and Logic: A Material Culture of Microphysics*. University of Chicago Press.
- Hopkins, E. J., Weisberg, D. S., & Taylor, J. C. V. (2016). The seductive allure is a reductive allure: People prefer scientific explanations that contain logically irrelevant reductive information. *Cognition*. https://doi.org/10.1016/j.cognition.2016.06.011
- Hopkins, E. J., Weisberg, D. S., & Taylor, J. C. V. (2019). Does expertise moderate the seductive allure of reductive explanations? *Acta Psychologica*, 198, 102890. https://doi.org/10.1016/j.actpsy.2019.102890
- Machamer, P., Darden, L., & Craver, C. F. (2000). Thinking about mechanisms. *Philosophy of Science*, 67(1), 1–25.
