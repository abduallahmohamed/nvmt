# The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems

By Abduallah Mohamed and Christian Claudel, 2026.
Web page: <https://abduallahmohamed.com/nvmt/read/>

- [Full PDF](https://github.com/abduallahmohamed/nvmt/releases/latest/download/nvmt-preprint.pdf)
- [Black and white paperback](https://www.amazon.com/dp/B0HXDVM5HX)
- [Color paperback](https://www.amazon.com/dp/B0HXDWRL1S)

**Field checks · 2 January 2027 · nvmt 0.6.1** · The new field supplement compares walking and driving on other phones, checks raw GPS during outages and separates hardware replays from accuracy tests. [Supplement (PDF)](https://abduallahmohamed.com/nvmt/field-review.pdf) · [Data and methods](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/FIELD-REVIEW.md)

**Tracker review · 2 January 2027** · nvmt 0.6.1. The tracker improved typical walking accuracy during GPS outages. On some routes the error grew. The digital supplement covers the six walks, driving tests, sensor clocks and the limits of online compass calibration. [Results and limits](https://abduallahmohamed.com/nvmt/library/#tracker-review)

## Before the chapters

- [Preface](../preface/index.md), p. xiii
- [Notation](../notation/index.md), p. xiv
- [Acronyms](../acronyms/index.md), p. xvii
- [How to Read This Book](../how-to-read-this-book/index.md), p. xxii

## [0. Introduction](../ch00-introduction/index.md)

- [0.1 What This Book Is, and What It Is Not](../ch00-introduction/what-this-book-is-and-what-it-is-not/index.md), p. 1
- [0.2 Who This Book Is For](../ch00-introduction/who-this-book-is-for/index.md), p. 2
- [0.3 What You Need First](../ch00-introduction/what-you-need-first/index.md), p. 3
- [0.4 How the Book Is Built](../ch00-introduction/how-the-book-is-built/index.md), p. 4
- [0.5 How to Read It, and What Comes With It](../ch00-introduction/how-to-read-it-and-what-comes-with-it/index.md), p. 5

## [1. Inside the IMU: Accelerometer, Gyroscope, Magnetometer](../ch01-inside-the-imu/index.md)

- [1.1 Why Start at the Sensor](../ch01-inside-the-imu/why-start-at-the-sensor/index.md), p. 6
- [1.2 Reference Frames and Sign Conventions](../ch01-inside-the-imu/reference-frames-and-sign-conventions/index.md), p. 7
- [1.3 The Accelerometer](../ch01-inside-the-imu/the-accelerometer/index.md), p. 10
- [1.4 The Gyroscope](../ch01-inside-the-imu/the-gyroscope/index.md), p. 22
- [1.5 Integration Consequences: Why Small Errors Become Big Drift](../ch01-inside-the-imu/integration-consequences/index.md), p. 30
- [1.6 The Magnetometer](../ch01-inside-the-imu/the-magnetometer/index.md), p. 35
- [1.7 Assessing a Sensor Before You Trust It](../ch01-inside-the-imu/assessing-a-sensor-before-you-trust-it/index.md), p. 47
- [1.8 Design and Placement Choices](../ch01-inside-the-imu/design-and-placement-choices/index.md), p. 52
- [1.9 Case Study: First Contact with a Real IMU Log](../ch01-inside-the-imu/case-study/index.md), p. 67
- [1.10 Takeaways and What’s Next](../ch01-inside-the-imu/takeaways-and-whats-next/index.md), p. 72

## [2. Online Calibration: Keeping the Magnetometer and IMU Honest in the Field](../ch02-online-calibration/index.md)

- [2.1 Why Calibration Cannot Stop at the Bench](../ch02-online-calibration/why-calibration-cannot-stop-at-the-bench/index.md), p. 75
- [2.2 Magnetometer Online Calibration](../ch02-online-calibration/magnetometer-online-calibration/index.md), p. 76
- [2.3 IMU (Accelerometer and Gyroscope) Online Calibration](../ch02-online-calibration/imu-accelerometer-and-gyroscope-online-calibration/index.md), p. 93
- [2.4 Gyroscope–Magnetometer Duality](../ch02-online-calibration/gyroscope-magnetometer-duality/index.md), p. 103
- [2.5 Case Study: Online Magnetometer Calibration on Real Data](../ch02-online-calibration/case-study/index.md), p. 107
- [2.6 Takeaways and What’s Next](../ch02-online-calibration/takeaways-and-whats-next/index.md), p. 110

## [3. Conditioning the Signal](../ch03-conditioning-the-signal/index.md)

- [3.1 Why a Clean Signal Is a Field Fiction](../ch03-conditioning-the-signal/why-a-clean-signal-is-a-field-fiction/index.md), p. 113
- [3.2 Transient Disturbances: Taps, Knocks, and Impacts](../ch03-conditioning-the-signal/transient-disturbances/index.md), p. 114
- [3.3 Continuous Vibration: Motors, HVAC, and the Road](../ch03-conditioning-the-signal/continuous-vibration/index.md), p. 119
- [3.4 The Limits of Recovery: What Filtering Cannot Undo](../ch03-conditioning-the-signal/the-limits-of-recovery/index.md), p. 122
- [3.5 Saturation and Clipping: Detection and Partial Reconstruction](../ch03-conditioning-the-signal/saturation-and-clipping/index.md), p. 126
- [3.6 Mechanical Stress and Strain: When the Mount Corrupts the Sensor](../ch03-conditioning-the-signal/mechanical-stress-and-strain/index.md), p. 131
- [3.7 Recovering from an Unknown State](../ch03-conditioning-the-signal/recovering-from-an-unknown-state/index.md), p. 133
- [3.8 Case Study: What Conditioning Buys on Real Data](../ch03-conditioning-the-signal/case-study/index.md), p. 135
- [3.9 Takeaways](../ch03-conditioning-the-signal/takeaways/index.md), p. 138

## [4. Attitude Filters: Turning Calibrated Signals into Orientation](../ch04-attitude-filters/index.md)

- [4.1 The Attitude Problem: From Calibrated Signals to Orientation](../ch04-attitude-filters/the-attitude-problem/index.md), p. 141
- [4.2 Building an Attitude Filter: The Method Landscape](../ch04-attitude-filters/building-an-attitude-filter/index.md), p. 146
- [4.3 6DOF vs 9DOF: What the Magnetometer Buys and Costs](../ch04-attitude-filters/6dof-vs-9dof/index.md), p. 156
- [4.4 Cold Start: Initializing the Filter](../ch04-attitude-filters/cold-start/index.md), p. 157
- [4.5 Benchmarking on Real Data: A Method Bake-Off](../ch04-attitude-filters/benchmarking-on-real-data/index.md), p. 160
- [4.6 Designing for Magnetic Disturbance Rejection](../ch04-attitude-filters/designing-for-magnetic-disturbance-rejection/index.md), p. 165
- [4.7 Temperature and the Filter](../ch04-attitude-filters/temperature-and-the-filter/index.md), p. 167
- [4.8 Operating the Filter: Dropouts, Delays, and Degenerate Motion](../ch04-attitude-filters/operating-the-filter/index.md), p. 169
- [4.9 Compute and Memory Budget](../ch04-attitude-filters/compute-and-memory-budget/index.md), p. 173
- [4.10 Capstone: The Configurable Attitude Pipeline](../ch04-attitude-filters/capstone/index.md), p. 174
- [4.11 Case Study: The Full Pipeline End-to-End on Real Data](../ch04-attitude-filters/case-study/index.md), p. 176
- [4.12 Takeaways and What’s Next](../ch04-attitude-filters/takeaways-and-whats-next/index.md), p. 178

## [5. GNSS: The Signal from Space](../ch05-gnss/index.md)

- [5.1 What GNSS Is, and Who Provides It](../ch05-gnss/what-gnss-is-and-who-provides-it/index.md), p. 181
- [5.2 The Signal Itself](../ch05-gnss/the-signal-itself/index.md), p. 182
- [5.3 The Hardware: Frequencies and Antennas](../ch05-gnss/the-hardware/index.md), p. 189
- [5.4 Differential GNSS](../ch05-gnss/differential-gnss/index.md), p. 190
- [5.5 Getting the First Fix](../ch05-gnss/getting-the-first-fix/index.md), p. 192
- [5.6 The Environment Wrecks the Signal](../ch05-gnss/the-environment-wrecks-the-signal/index.md), p. 194
- [5.7 Why GNSS Errors Are Not Gaussian](../ch05-gnss/why-gnss-errors-are-not-gaussian/index.md), p. 201
- [5.8 Conditioning and Enhancing the GNSS Signal](../ch05-gnss/conditioning-and-enhancing-the-gnss-signal/index.md), p. 204
- [5.9 Case Study: Conditioning Across Environments](../ch05-gnss/case-study/index.md), p. 206
- [5.10 Takeaways](../ch05-gnss/takeaways/index.md), p. 207

## [6. Outdoor Tracking: Fusing IMU and GPS](../ch06-outdoor-tracking/index.md)

- [6.1 From Attitude to a Moving Track](../ch06-outdoor-tracking/from-attitude-to-a-moving-track/index.md), p. 211
- [6.2 The Loosely-Coupled EKF](../ch06-outdoor-tracking/the-loosely-coupled-ekf/index.md), p. 212
- [6.3 From Double Integration to IMU Preintegration](../ch06-outdoor-tracking/from-double-integration-to-imu-preintegration/index.md), p. 218
- [6.4 Where Do You Fuse? Geodetic versus Local NED](../ch06-outdoor-tracking/where-do-you-fuse-geodetic-versus-local-ned/index.md), p. 220
- [6.5 Cold Start: The First Barrier](../ch06-outdoor-tracking/cold-start/index.md), p. 223
- [6.6 Metrics That Do Not Lie](../ch06-outdoor-tracking/metrics-that-do-not-lie/index.md), p. 225
- [6.7 Trusting the Fix: Modeling Its Noise and Rejecting Outliers](../ch06-outdoor-tracking/trusting-the-fix/index.md), p. 229
- [6.8 Barometric Height: A Second Aid for the Vertical Channel](../ch06-outdoor-tracking/barometric-height/index.md), p. 234
- [6.9 When the Stream Misbehaves: Outages, Dropouts, and Late Fixes](../ch06-outdoor-tracking/when-the-stream-misbehaves/index.md), p. 240
- [6.10 The Honest Ceiling of Loosely-Coupled Tracking](../ch06-outdoor-tracking/the-honest-ceiling-of-loosely-coupled-tracking/index.md), p. 244
- [6.11 Case Study: Benchmarking the Outdoor Tracker](../ch06-outdoor-tracking/case-study/index.md), p. 245
- [6.12 Takeaways](../ch06-outdoor-tracking/takeaways/index.md), p. 249

## [7. Classical Motion Models: What Drives the State Between Fixes](../ch07-classical-motion-models/index.md)

- [7.1 The Inertial Sensor Wears Two Hats](../ch07-classical-motion-models/the-inertial-sensor-wears-two-hats/index.md), p. 252
- [7.2 The Classical Motion Models](../ch07-classical-motion-models/the-classical-motion-models/index.md), p. 256
- [7.3 Choosing, Blending, and Switching Between Models](../ch07-classical-motion-models/choosing-blending-and-switching-between-models/index.md), p. 267
- [7.4 When the Inertial Stream Is Not Enough: Control Inputs](../ch07-classical-motion-models/when-the-inertial-stream-is-not-enough/index.md), p. 271
- [7.5 Takeaways](../ch07-classical-motion-models/takeaways/index.md), p. 276

## [8. Learned Motion Models: From the Inertial Window to a Trusted Increment](../ch08-learned-motion-models/index.md)

- [8.1 Learned Motion Models with the Inertial Stream as Input](../ch08-learned-motion-models/learned-motion-models-with-the-inertial-stream-as-input/index.md), p. 281
- [8.2 The Manifold Is Simple; the Long Tail Is Not](../ch08-learned-motion-models/the-manifold-is-simple-the-long-tail-is-not/index.md), p. 292
- [8.3 Running It on the Device](../ch08-learned-motion-models/running-it-on-the-device/index.md), p. 298
- [8.4 What the Model Outputs: Deterministic, Gaussian, Mixture, Generative](../ch08-learned-motion-models/what-the-model-outputs/index.md), p. 301
- [8.5 Trusting the Uncertainty](../ch08-learned-motion-models/trusting-the-uncertainty/index.md), p. 304
- [8.6 Assessing a Motion Model Honestly](../ch08-learned-motion-models/assessing-a-motion-model-honestly/index.md), p. 314
- [8.7 Putting the Learned Model in the Filter](../ch08-learned-motion-models/putting-the-learned-model-in-the-filter/index.md), p. 330
- [8.8 Case Study: Tracking Through a Satellite Dropout](../ch08-learned-motion-models/case-study/index.md), p. 341
- [8.9 Takeaways](../ch08-learned-motion-models/takeaways/index.md), p. 346

## [9. Motion Prediction: Asking What Happens Next](../ch09-motion-prediction/index.md)

- [9.1 Three Things Called Prediction, and Why You Want the Third](../ch09-motion-prediction/three-things-called-prediction/index.md), p. 351
- [9.2 What a Predictor Owes: Horizon, Form, and Score](../ch09-motion-prediction/what-a-predictor-owes/index.md), p. 353
- [9.3 How the Field Predicts Motion](../ch09-motion-prediction/how-the-field-predicts-motion/index.md), p. 358
- [9.4 What the Device Can Feed, and What It Can Afford](../ch09-motion-prediction/what-the-device-can-feed-and-what-it-can-afford/index.md), p. 373
- [9.5 Prediction as a Prior Inside the Filter](../ch09-motion-prediction/prediction-as-a-prior-inside-the-filter/index.md), p. 376
- [9.6 When Prediction Is Useless, and When It Is Harmful](../ch09-motion-prediction/when-prediction-is-useless-and-when-it-is-harmful/index.md), p. 380
- [9.7 Shared Intent: What Connectivity Buys](../ch09-motion-prediction/shared-intent/index.md), p. 382
- [9.8 Case Study: What the Predictor Adds to the Complete Tracker](../ch09-motion-prediction/case-study/index.md), p. 384
- [9.9 Takeaways](../ch09-motion-prediction/takeaways/index.md), p. 391

## [10. Tightly-Coupled Fusion: One Filter, All the States](../ch10-tightly-coupled-fusion/index.md)

- [10.1 The Coupling Plane: Two Questions, Three Landmarks](../ch10-tightly-coupled-fusion/the-coupling-plane/index.md), p. 394
- [10.2 The Tightly-Coupled Measurement Model](../ch10-tightly-coupled-fusion/the-tightly-coupled-measurement-model/index.md), p. 398
- [10.3 Fusing Through Partial Visibility](../ch10-tightly-coupled-fusion/fusing-through-partial-visibility/index.md), p. 404
- [10.4 Per-Satellite Integrity and Correlated Errors](../ch10-tightly-coupled-fusion/per-satellite-integrity-and-correlated-errors/index.md), p. 407
- [10.5 One State for Everything: The Self-Calibrating Filter](../ch10-tightly-coupled-fusion/one-state-for-everything/index.md), p. 412
- [10.6 Tuning, Scheduling, and Debugging One Big Filter](../ch10-tightly-coupled-fusion/tuning-scheduling-and-debugging-one-big-filter/index.md), p. 420
- [10.7 The Same Filter, Many Estimators](../ch10-tightly-coupled-fusion/the-same-filter-many-estimators/index.md), p. 424
- [10.8 A Glimpse of Carrier Phase](../ch10-tightly-coupled-fusion/a-glimpse-of-carrier-phase/index.md), p. 434
- [10.9 Practical Realities of Raw-Measurement Fusion](../ch10-tightly-coupled-fusion/practical-realities-of-raw-measurement-fusion/index.md), p. 436
- [10.10 The Complete System, from Raw Sensor to Here](../ch10-tightly-coupled-fusion/the-complete-system-from-raw-sensor-to-here/index.md), p. 438
- [10.11 Case Study: Tight Versus Loose on Raw Measurements](../ch10-tightly-coupled-fusion/case-study/index.md), p. 441
- [10.12 Takeaways](../ch10-tightly-coupled-fusion/takeaways/index.md), p. 446

## [11. Multirate Fusion: When Measurements Arrive Late](../ch11-multirate-fusion-and-delayed-measurements/index.md)

- [11.1 Different Rates, Different Clocks, Different Problems](../ch11-multirate-fusion-and-delayed-measurements/different-rates-different-clocks-different-problems/index.md), p. 450
- [11.2 The Residual Belongs to a Time](../ch11-multirate-fusion-and-delayed-measurements/the-residual-belongs-to-a-time/index.md), p. 453
- [11.3 Put Every Event on the Same Timeline](../ch11-multirate-fusion-and-delayed-measurements/put-every-event-on-the-same-timeline/index.md), p. 454
- [11.4 Rewind, Correct, and Replay](../ch11-multirate-fusion-and-delayed-measurements/rewind-correct-and-replay/index.md), p. 456
- [11.5 Keep a Historical State: Stochastic Cloning](../ch11-multirate-fusion-and-delayed-measurements/keep-a-historical-state/index.md), p. 459
- [11.6 Keep the Recent Trajectory Editable](../ch11-multirate-fusion-and-delayed-measurements/keep-the-recent-trajectory-editable/index.md), p. 461
- [11.7 How Much History Can the System Afford?](../ch11-multirate-fusion-and-delayed-measurements/how-much-history-can-the-system-afford/index.md), p. 464
- [11.8 Choose the Method by Its Contract](../ch11-multirate-fusion-and-delayed-measurements/choose-the-method-by-its-contract/index.md), p. 465
- [11.9 Case Study: The Same Walk, Different Arrival Times](../ch11-multirate-fusion-and-delayed-measurements/case-study/index.md), p. 467
- [11.10 Takeaways](../ch11-multirate-fusion-and-delayed-measurements/takeaways/index.md), p. 473

## [12. Cold Start: The Art of the First Estimate](../ch12-cold-start/index.md)

- [12.1 Every Filter Starts Somewhere](../ch12-cold-start/every-filter-starts-somewhere/index.md), p. 476
- [12.2 How Started Is Started? Precision Tiers](../ch12-cold-start/how-started-is-started-precision-tiers/index.md), p. 479
- [12.3 Starting the Attitude: One Vector Short of an Orientation](../ch12-cold-start/starting-the-attitude/index.md), p. 485
- [12.4 The Boot Window: Solve the Whole Thing Once, Then Recurse](../ch12-cold-start/the-boot-window/index.md), p. 490
- [12.5 Signals This Book Has Not Used Yet](../ch12-cold-start/signals-this-book-has-not-used-yet/index.md), p. 497
- [12.6 Priors, History, and Making the Next Start Warm](../ch12-cold-start/priors-history-and-making-the-next-start-warm/index.md), p. 504
- [12.7 The Pedestrian Case: Standing Still Is the Hard Start](../ch12-cold-start/the-pedestrian-case/index.md), p. 508
- [12.8 When the Cold Start Is Wrong](../ch12-cold-start/when-the-cold-start-is-wrong/index.md), p. 509
- [12.9 Designing for Cold Start](../ch12-cold-start/designing-for-cold-start/index.md), p. 517
- [12.10 Case Study: Three Starts, Two Routes](../ch12-cold-start/case-study/index.md), p. 519
- [12.11 Takeaways](../ch12-cold-start/takeaways/index.md), p. 524

## [13. Production Assessment: What the Field Tells You](../ch13-production-assessment/index.md)

- [13.1 The System You Shipped Is Not the System You Measured](../ch13-production-assessment/the-system-you-shipped-is-not-the-system-you-measured/index.md), p. 530
- [13.2 Stages of a Rollout, and What Each One Can Tell You](../ch13-production-assessment/stages-of-a-rollout-and-what-each-one-can-tell-you/index.md), p. 533
- [13.3 Telemetry: Serious Measurement Through a Narrow Pipe](../ch13-production-assessment/telemetry/index.md), p. 535
- [13.4 Measuring People Without Watching Them](../ch13-production-assessment/measuring-people-without-watching-them/index.md), p. 544
- [13.5 Per-Sensor Health at Fleet Scale](../ch13-production-assessment/per-sensor-health-at-fleet-scale/index.md), p. 549
- [13.6 The Ground Moves: Shift, Bias, and Feedback](../ch13-production-assessment/the-ground-moves/index.md), p. 552
- [13.7 Datasets That Chase the Field](../ch13-production-assessment/datasets-that-chase-the-field/index.md), p. 561
- [13.8 Every Hardware Revision Is a New Sensor](../ch13-production-assessment/every-hardware-revision-is-a-new-sensor/index.md), p. 567
- [13.9 Sensors Age](../ch13-production-assessment/sensors-age/index.md), p. 571
- [13.10 Running the Loop: Triage, Ownership, and Release Gates](../ch13-production-assessment/running-the-loop/index.md), p. 576
- [13.11 Case Study: Reading a Fleet That Was Never Instrumented](../ch13-production-assessment/case-study/index.md), p. 579
- [13.12 Takeaways](../ch13-production-assessment/takeaways/index.md), p. 584

## [14. Specialized Agents: Teaching a Model Your Field](../ch14-specialized-agents/index.md)

- [14.1 The Assistant That Has Not Read Your Field](../ch14-specialized-agents/the-assistant-that-has-not-read-your-field/index.md), p. 591
- [14.2 What a Specialized Agent Actually Is](../ch14-specialized-agents/what-a-specialized-agent-actually-is/index.md), p. 593
- [14.3 The Construction, Shown](../ch14-specialized-agents/the-construction-shown/index.md), p. 598
- [14.4 Designing an A/B You Can Believe](../ch14-specialized-agents/designing-an-a-b-you-can-believe/index.md), p. 602
- [14.5 What the Comparison Showed](../ch14-specialized-agents/what-the-comparison-showed/index.md), p. 608
- [14.6 Personas: A Development History as a Consultant](../ch14-specialized-agents/personas/index.md), p. 619
- [14.7 What Specialization Does Not Fix](../ch14-specialized-agents/what-specialization-does-not-fix/index.md), p. 622
- [14.8 Case Study: A Failure in This Book’s Own Filter](../ch14-specialized-agents/case-study/index.md), p. 625
- [14.9 Takeaways](../ch14-specialized-agents/takeaways/index.md), p. 632

## [15. The Self-Improving Loop: An Actor on Every Stage, a Human on Top](../ch15-the-self-improving-loop/index.md)

- [15.1 Self-Improving Systems Predate Agents](../ch15-the-self-improving-loop/self-improving-systems-predate-agents/index.md), p. 642
- [15.2 The Loop, Stage by Stage](../ch15-the-self-improving-loop/the-loop-stage-by-stage/index.md), p. 644
- [15.3 Who Is Allowed to Change What](../ch15-the-self-improving-loop/who-is-allowed-to-change-what/index.md), p. 648
- [15.4 Proposals in Parallel, and How They Are Triaged](../ch15-the-self-improving-loop/proposals-in-parallel-and-how-they-are-triaged/index.md), p. 652
- [15.5 How a Loop Fools Itself](../ch15-the-self-improving-loop/how-a-loop-fools-itself/index.md), p. 655
- [15.6 What the Loop Actually Produced](../ch15-the-self-improving-loop/what-the-loop-actually-produced/index.md), p. 660
- [15.7 Three Ways to Get the Same Work Done](../ch15-the-self-improving-loop/three-ways-to-get-the-same-work-done/index.md), p. 668
- [15.8 What the Loop Does Not Fix](../ch15-the-self-improving-loop/what-the-loop-does-not-fix/index.md), p. 673
- [15.9 Case Study: The Same Failure, Run by the Loop](../ch15-the-self-improving-loop/case-study/index.md), p. 675
- [15.10 Takeaways](../ch15-the-self-improving-loop/takeaways/index.md), p. 685

## [16. Conclusion: From Sensors to Specifications](../ch16-conclusion/index.md)

- [16.1 What the Book Built](../ch16-conclusion/what-the-book-built/index.md), p. 688
- [16.2 The Habits That Outlast the Chapters](../ch16-conclusion/the-habits-that-outlast-the-chapters/index.md), p. 691
- [16.3 From Hand-Tailoring to Data-Driven](../ch16-conclusion/from-hand-tailoring-to-data-driven/index.md), p. 692
- [16.4 From Inspecting Code to Judging Behaviour](../ch16-conclusion/from-inspecting-code-to-judging-behaviour/index.md), p. 693
- [16.5 What Is Still Unsolved](../ch16-conclusion/what-is-still-unsolved/index.md), p. 694
- [16.6 The Work That Does Not Automate](../ch16-conclusion/the-work-that-does-not-automate/index.md), p. 695

## After the chapters

- [References](../references/index.md), p. 696
- [About the Authors](../about-the-authors/index.md), p. 723

## Cite this book

Mohamed, A. and Claudel, C. (2026). The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/

```bibtex
@book{mohamed2026nvmt,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  url       = {https://abduallahmohamed.com/nvmt/}
}
```

ISBN 9798153036342 is the black-and-white edition. The color edition is ISBN 9798153040776.

## For AI agents

- What this is: The contents page of the web version of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/read/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/read/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this book” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: All chapter code is under book/code/ in the repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
