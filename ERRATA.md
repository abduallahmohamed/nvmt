# Errata

*The Field Guide to Non-Visual Motion Tracking*, first edition (December 2026): both paperback editions, the PDF and the web version.

We re-ran the book's experiments in January 2027, after one of the authors questioned a result. Every number printed in the book comes out of the book's own code exactly as printed. The problems below are in what some of those numbers were taken to show: a run that was set up wrongly, a comparison that left out a simple alternative, or a general statement that rested on one lucky run. Each item was confirmed by two independent re-runs.

Errors are horizontal, in metres, and lower is better. Where two numbers are given, they are the middle error and the error that 90% of the time is not exceeded.

## Wrong

**1. Chapter 6, Section 6.11 (case study), the car row: "2.61 / 4.29 m".**
The run was started facing north at zero speed, while the car was moving at 33.6 m/s towards the south-southeast. The text does not say so. Started from the first GPS course and speed, the tracker gives 0.30 / 0.49 m. A simple filter on GPS alone, using the speed the receiver reports, gives 0.18 / 0.35 m on the same drive, so with steady GPS the tracker is not the better of the two.

**2. Chapter 6, opening: the tracker gives "a position track a receiver alone cannot".**
Not on foot with steady GPS. On six walks the tracker and a simple filter on GPS alone are equal (2.82 and 2.80 m). The statement holds for a car when fixes are sparse or missing and the tracker starts from the GPS course: with one fix every 10 s, 3.0 m against 14.9 m, better on 63 of 64 drives.

**3. Chapter 6, Section 6.5 (cold start): heading settles to "about 7 degrees", and "Motion did" that.**
The 7 degrees is how sure the tracker says it is, not how right it is. Started from eight different headings on the same walk, the eight estimates are still 31 to 82 degrees apart when the walk ends. Walking did not reveal the heading of a hand-held sensor.

**4. Chapter 6, Section 6.11: the filter "runs conservative".**
That was read from one statistic. For position the filter is overconfident: it states 4.35 m where the real error is 12.40 m (both root-mean-square). The same paragraph says the fix noise was "widened"; it is the receiver's own reported accuracy with a 1 m floor.

**5. Chapter 6: with fixes thinned to one every 5 or 10 s.**
The chapter recommends thinning and says an earlier runaway was cured. On the chapter's own walk, 2 of 6 thinned runs still lose the track by tens of kilometres, because the gate refuses good fixes.

**6. Chapter 10, Section 10.5: a changing turn cuts the lever-arm error "by a fifth" and "a third".**
The ten runs behind those figures shared one set of random noise, so they were one trial, not ten. With fresh noise, the forward error does not shrink. The sideways error does, and a changing turn still does better than a constant one. Corrected figures will be in the online edition.

**7. Chapter 12, opening and Section 12.10 (case study): a good starting position "converges faster" and "buys position".**
On the real walks, a start that honestly admits a 2 km uncertainty reaches the same accuracy as the good start. That comparison was computed and not printed. A good starting heading does help, in simulation.

**8. Chapter 12, Section 12.10: settling time exposes a run that has gone wrong.**
A wrong start loses the track on 4 of 6 walks, and some of those runs still pass the settling test. The count of refused fixes does separate them.

## Unfair comparisons (the number is right, a simple alternative was left out)

**9. Chapter 6: "30 s without GPS: about 145 m".**
On the same gaps, holding the last speed and direction gives 16 m. Over 108 gaps on six walks: tracker 42 / 155 m, holding speed 19 / 44 m. For a car started from the GPS course it is the other way round: tracker 51 / 113 m, holding speed 152 / 346 m.

**10. Chapter 9, Sections 9.8 and 9.9: "The complete tracker does the work" (60 s without GPS, 134.6 m down to 57.9 m, or 24.7 m with the gyro course).**
The comparison was with coasting only. Holding the last velocity gives 56.2 m. Holding the last speed and turning with the gyro gives 12.0 m, and does better than the printed 24.7 m on 43 of 45 gap positions. Part of that margin is a better starting speed; started from the tracker's own state the simple rule gives 15.5 m and wins on 33 of 45.

**11. Chapter 9, Section 9.8: "ahead of the coast ... at every length".**
True for the sideways error only. Total error at 10 s is worse (6.8 m against 5.5 m).

**12. Chapter 13, Sections 13.11 and 13.12: "one number does not do both".**
One statistic that was computed and not printed comes close: it flags 10 of the 16 sessions, against 12 for the best detector. It was one of 26 tried, so this is weaker evidence than it looks in either direction.

## Overstated

**13. Chapter 7, Section 7.4: the no-sideways rule for a car is the "highest-value" addition.**
The book does not test it. Tested since: sideways only, it halves the error in a 30 s gap (53 m to 24 m). With the vertical rule the book also describes, it helps much less (45 m) and makes some drives worse, because real roads slope. It is cheap and useful in long gaps, and needs care on hills and with a sensor that is not mounted squarely.

**14. Chapter 10, Sections 10.11 and 10.12: "about a factor of ten".**
Over ten runs with different noise the middle value is about 5 to 7, and the range is wide (from below 1 to well above 10).

**15. Chapter 10: tight gates "never" recover; the 99.9% gate does.**
Both are too strong. With other noise the track is lost at every gate setting in some runs, less often with the wider gate.

**16. Chapter 10, case study: process noise at four times nominal.**
That value was chosen on the same scenario the result is reported on. It is the same in every arm, so the comparison stands; it should have been said.

## Understated

**17. Chapter 11, Section 11.9: replay beats the shortcut "only on median error".**
On 22 car drives replay is better on every one (1.6 m against 8.4 m at the 90% mark).

## What we checked and found sound

Chapter 8's comparisons (its baselines are fair and include the simple ones). Chapter 7's ranking of the switching models (scored without looking ahead: 0.79 and 0.74 m, same order). Chapter 11's equal starts for every method. Chapter 13's false-alarm rate.

## Not yet checked

One experiment in Chapter 13 needs recordings we could not load. Some further runs were left out for time and are planned.

## Status

The online edition (web version and PDF) is being corrected. This page will list the date each item is fixed there. The printed editions carry the text as first published.
