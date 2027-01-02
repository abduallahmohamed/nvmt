# Errata

*The Field Guide to Non-Visual Motion Tracking*, first edition (December 2026): both paperback editions, the PDF and the web version.

We re-ran the book's experiments in January 2027, after one of the authors questioned a result. Every number printed in the book comes out of the book's own code exactly as printed. The problems below are in what some of those numbers were taken to show: a run that was set up wrongly, a comparison that left out a simple alternative, or a general statement that rested on one lucky run. Each item was confirmed by two independent re-runs.

Errors are horizontal, in metres, and lower is better. Where two numbers are given, they are the middle error and the error that 90% of the time is not exceeded.

## Wrong

**1. Chapter 6, Section 6.11 (case study), the car row: "2.61 / 4.29 m".**
The run was started facing north at zero speed, while the car was moving at 33.6 m/s towards the south-southeast. The text does not say so. Started from the first GPS course and speed, the tracker gives 0.30 / 0.49 m. A simple filter on GPS alone, using the speed the receiver reports, gives 0.18 / 0.35 m on the same drive, so with steady GPS the tracker is not the better of the two.

**2. Chapter 6, opening: the tracker gives "a position track a receiver alone cannot".**
Not on foot with steady GPS. On six walks the tracker and a simple filter on GPS alone are equal (2.82 and 2.80 m). The statement holds for a car when fixes are sparse or missing and the tracker starts from the GPS course: with one fix every 10 s, 2.9 m against 16.1 m on the 22 drives the book's code ships with, better on all 22 (3.0 m against 14.9 m, 63 of 64, with 42 further drives).

**3. Chapter 6, Section 6.5 (cold start): heading settles to "about 7 degrees", and "Motion did" that.**
The 7 degrees is how sure the tracker says it is, not how right it is. Started from eight different headings on the same walk, the eight estimates are still 31 to 82 degrees apart when the walk ends. Walking did not reveal the heading of a hand-held sensor.

**4. Chapter 6, Section 6.11: the filter "runs conservative".**
That was read from one statistic. For position the filter is overconfident: it states 4.35 m where the real error is 12.40 m (both root-mean-square). The same paragraph says the fix noise was "widened"; it is the receiver's own reported accuracy with a 1 m floor.

**5. Chapter 6: with fixes thinned to one every 5 or 10 s.**
The chapter recommends thinning and says an earlier runaway was cured. On the chapter's own walk, 2 of 6 thinned runs still lose the track by tens of kilometres, because the gate refuses good fixes.

**6. Chapter 10, Section 10.5: a changing turn cuts the lever-arm error "by a fifth" and "a third".**
The ten runs behind those figures shared one set of random noise, so they were one trial, not ten. With fresh noise, over 200 runs, a changing turn leaves the forward error where it started (1.00 of the starting error) and brings the sideways error down to 0.78. A constant turn makes both worse (1.29 and 1.33), so a changing turn still does better than a constant one. The statement that the lever arm converges once the heading is pinned is also withdrawn. It came from the same shared noise. With fresh noise and the heading pinned, the error still ends at about 1.3 times its starting value.

**7. Chapter 12, opening and Section 12.10 (case study): a good starting position "converges faster" and "buys position".**
On the real walks, a start that honestly admits a 2 km uncertainty reaches the same accuracy as the good start. That comparison was computed and not printed. A good starting heading does help, in simulation.

**8. Chapter 12, Section 12.10: settling time exposes a run that has gone wrong.**
A wrong start loses the track on 4 of 6 walks, and some of those runs still pass the settling test. What separates them is the number of fixes refused after the first minute: none in every run that recovered, 95 or more in every run that diverged. The count in the first minute is the same for both.

## Unfair comparisons (the number is right, a simple alternative was left out)

**9. Chapter 6: "30 s without GPS: about 145 m".**
On the same gaps, holding the last speed and direction gives 16 m. Over 108 gaps on six walks: tracker 42 / 155 m, holding speed 19 / 44 m. For a car started from the GPS course it is the other way round: tracker 51 / 113 m, holding speed 152 / 346 m.

**10. Chapter 9, Sections 9.8 and 9.9: "The complete tracker does the work" (60 s without GPS, 134.6 m down to 57.9 m, or 24.7 m with the gyro course).**
The comparison was with coasting only. Holding the last velocity gives 56.2 m. Holding the last speed and turning with the gyro gives 11.6 m, and does better than the printed 24.7 m on 43 of 45 gap positions. Part of that margin is a better starting speed; started from the tracker's own state the simple rule gives 15.3 m and wins on 33 of 45.

**11. Chapter 9, Section 9.8: "ahead of the coast ... at every length".**
True for the sideways error only. Total error at 10 s is worse (6.8 m against 5.5 m).

**12. Chapter 13, Sections 13.11 and 13.12: "one number does not do both".**
One statistic that was computed and not printed comes close: it flags 10 of the 16 sessions, against 12 for the best detector. It was one of 26 tried, so this is weaker evidence than it looks in either direction.

## Overstated

**13. Chapter 7, Section 7.4: the no-sideways rule for a car is the "highest-value" addition.**
The book does not test it. Tested since: sideways only, it halves the error in a 30 s gap (53 m to 24 m). With the vertical rule the book also describes, it helps much less (45 m) and makes some drives worse, because real roads slope. It is cheap and useful in long gaps, and needs care on hills and with a sensor that is not mounted squarely.

**14. Chapter 10, Sections 10.11 and 10.12: "about a factor of ten".**
Over 40 runs with different noise the middle value is 7, and the range is wide, from 0.7 to 61. In 2 of the 40 runs the filter that used the extra measurements ended worse than the control.

**15. Chapter 10: tight gates "never" recover; the 99.9% gate does.**
Both are too strong. Over 40 runs with different noise, the track is lost in 24 runs with the 95% gate, 15 with the 99% gate and 10 with the 99.9% gate. A wider gate helps, and it is not a cure.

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

The online edition (the web version and the PDF) was corrected on 2 January 2027. Every item above is fixed there, and other chapters that repeated a corrected claim were brought into line. Page numbers in the corrected PDF can differ from the paperback. The printed editions carry the text as first published.

## Companion software, 2 January 2027

**Which results apply to my copy?** The corrections above concern the first edition. The following findings concern the tracker library. The first set of fixes shipped in nvmt 0.6.0. Version 0.6.1 includes the later corrections below. Upgrade with python -m pip install --upgrade nvmt==0.6.1. The chapter experiments and their error measures remain as documented above.

**Timing and replay.** During testing, applying a clock correction twice made valid GPS fixes appear stale. Late wheel readings could alter the path after the history limit, and the requested output rate could affect which bicycle controls were accepted. Version 0.6.0 maps each clock once, checks age at arrival and replays eligible controls in measurement order. With 0.5.0, put all sensors on one time base before use and check results against a recording with ordered measurements.

**Raw satellites and session reports.** Tight fusion requires integer satellite IDs and measurement timestamps. It rejects a configured GPS delay or output rate. Session reports now compare received samples with the nominal IMU rate and omit magnetic checks when the field record is incomplete.

**Walking through a GPS outage.** The tracker could keep applying the last walking speed after a stop and miss part of a turn after the last fix. Across six walks the median of the per-walk 90th-percentile horizontal errors fell from 12.32 to 8.04 m for 30-second gaps and from 25.55 to 18.55 m for 60-second gaps. Individual routes could worsen. These figures measure errors throughout each gap. Chapter 9 also reports errors at the end of a gap, a different question.

**Calibration.** An old accelerometer correction could affect a new fit. The revised calibration starts from raw readings and rejects unusable inputs. Online compass calibration needs enough rotation. In 11 of 39 BROAD trials the measurements never covered enough orientations for a fit. Those trials have no online compass score.

## Field checks and nvmt 0.6.1, 2 January 2027

**Chapter 4, body axes.** On BROAD trial 31, the chapter's Madgwick heading RMSE changed from 1.58° to 2.50° when we expressed the same motion in Forward-Right-Down and converted the result back. The live tracker scored 2.36°. Projecting the gradient onto the quaternion tangent plane before normalization gave 2.20° in both frames. This diagnostic experiment leaves both published implementations unchanged.

**Chapters 6, 7 and 9, transfer to other devices.** The six-walk results depend on the device, route and location source. On four external phone recordings the walking tracker reduced gap P90 relative to the location-only tracker on one. At five seconds, median recording P90 was 17.09 m for constant velocity and 17.14 m for learned prediction. The S2 participant was excluded from training, but S2 scores influenced selection of the underlying motion network. Treat those results as development comparisons.

**Chapters 10 to 13, startup and replay.** Version 0.6.0 can report a confident heading at rest, smooth across a position reset and miscount replayed fixes. In 0.6.1, the tracker requires sufficient motion for a course heading, stops loose smoothing at a position reset and records final GPS decisions. Loose smoothing still accepts only IMU and GPS measurements directly. After duplicate removal the raw GPS filter now sorts satellite IDs and screens each epoch against a common predicted state. All eight stationary starts left heading unknown. Tight fusion reached 56.28 m P90 on one phone despite a 3.14 m median across seven moving starts. Subtracting a common Doppler drift reduced that error to 2.62 m but made all six other traces worse. Version 0.6.1 keeps the original clock model.

**Chapter 11, corrections between IMU samples.** Version 0.6.0 can label a smoothed state with a later correction time than the state actually reached. A 20 m/s straight-line replay briefly moved backwards. Both 0.6.1 smoothers and the raw satellite filter now split the IMU step at the correction. Input checks also flag expired readings and use receipt order for duplicate GPS timestamps.

**Chapter 7, hardware evidence.** The robot, quadrotor and boat setups now have recorded hardware replays. Their references cannot establish absolute accuracy. On one quadrotor flight, removing pressure helped in one GPS gap and hurt in another.

The [online field supplement](https://abduallahmohamed.com/nvmt/field-review.pdf) and [field report](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/FIELD-REVIEW.md) give the data, limitations and version for each comparison. The printed books are unchanged.
