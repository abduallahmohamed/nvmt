# 6.8 Barometric Height: A Second Aid for the Vertical Channel

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 6, Outdoor Tracking: Fusing IMU and GPS. Printed pages 234 to 239.  
Web page: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/barometric-height/>

> **Key Idea**
>
> A barometer gives height a reference independent of the satellites. Its absolute height is poor and drifts with the weather, so its offset becomes one extra filter state, learned while fixes arrive. It steadies the vertical, most through an outage, with no horizontal gain shown.

A nine-axis inertial unit, accelerometer, gyroscope and magnetometer, plus a barometer, is commonly sold as a ten-degree-of-freedom sensor. The count is of sensing axes, not of filter states, and the tenth axis is the one the baseline tracker leaves unused. Its job is the vertical channel. Section 6.6 showed that after fusion the vertical need not be worse than the horizontal, because tilt leaks gravity sideways and not up. What it did not change is that the vertical has the weakest reference of the three axes. The satellite height is one and a half to three times noisier than the horizontal fix, and during an outage nothing holds the vertical at all: the height error then double-integrates whatever error remains in the accelerometer bias along gravity. A full strapdown mechanization has a worse problem besides. Gravity weakens with height, so a height error mis-predicts gravity in the direction that grows the error, an instability with a time constant near ten minutes, which is why aircraft inertial systems damp the vertical channel with barometric altitude [110, 111]. The constant-gravity model of eq. (6.3) does not carry that instability, so on a walk the bias term dominates, but the lesson is the same. The vertical channel wants a height sensor of its own, independent of satellite geometry, and the barometer is the cheap one already on the board.

**From pressure to height.** A barometer measures static air pressure, which falls with height because each layer of air carries the weight of the air above it. Integrating that hydrostatic balance through a standard atmosphere, whose temperature falls linearly with height, gives the barometric formula [229]

$$
h_{\mathrm{baro}} = 44\,331\,\mathrm{m}\,\Big[\,1 - \big(P_{\mathrm{s}}/P_0\big)^{0.1903}\Big], \qquad P_0 = 101\,325\,\mathrm{Pa}, \tag{6.8}
$$

with $P_{\mathrm{s}}$ the measured static pressure, $P_0$ the standard sea-level pressure, and the standard sea-level temperature, lapse rate and gas constants folded into the two numbers. The conversion happens upstream of the filter, like any sensor model; the filter sees a height. Near the ground the slope is what matters: about twelve pascals per meter, so one pascal is about eight centimeters of height [273]. That single number explains the sensor’s character. Its resolution is fine, since a consumer barometer resolves pressure differences of a pascal or a few, tens of centimeters [208, 348]. Its absolute height is poor, because $P_0$ in eq. (6.8) is the standard sea-level pressure, not today’s, and the air at a fixed height does not hold still. Temperature enters only as a scale factor on height *differences*, about a third of a percent per kelvin of error in the layer temperature, which is small beside everything that follows.

**Three kinds of error, three different remedies.** The errors on a barometric height sort by timescale, and each timescale gets a different tool, collected in table 6.2. Fast noise, from the sensor itself and from turbulent airflow, is not quite white: it is correlated over a few samples and whiter only at longer lags [273]. It belongs in a measurement covariance $\boldsymbol{R}$, built and inflated exactly as section 6.7 built it for the fix. Slow offset is the large term. The reference pressure is wrong by whatever the weather is doing today, in one room, a phone disagreed with a reference barometer by over three hundred pascals and two phones with each other by about two hundred, tens of meters out of the box [348], and the weather then moves the pressure at a fixed height by tens of pascals per hour, several meters of apparent climb while the device sits on a desk [208, 348]. That is not noise to be averaged but a slowly varying quantity to be tracked, so it becomes a state. Between the two sit the transients: a door opening into a pressurized building, a window, the move from indoors to outdoors, a gust, each worth twenty to a hundred pascals, two to eight meters, arriving within seconds [208]. They are neither white nor slow, and they are what the Mahalanobis gate of section 6.7 is for. A vehicle adds one more: air moving past the port adds a dynamic pressure of half the air density times the speed squared, several hundred pascals at highway speed, so an automotive barometer must be placed and vented to sense static pressure only.

**Table 6.2.** Barometric height errors sorted by timescale, with the magnitude in pressure and in apparent height (twelve pascals per meter) and the filter mechanism that handles each. Magnitudes are orders from the cited measurements, not a specification of any one part [208, 273, 348].

| Source | Pressure | Height | Timescale | Handled by |
| --- | --- | --- | --- | --- |
| Sensor noise, quantization | 1–5 Pa | 0.1–0.4 m | per sample | $\boldsymbol{R}$ |
| Device-to-device offset | up to ${\sim}$300 Pa | up to ${\sim}$25 m | fixed | offset state, seeded from a fix |
| Weather | tens of Pa per hour; ${\sim}$100 Pa daily cycle | meters per hour | hours | offset state, random walk |
| Door, window, indoor to outdoor | 20–30 Pa | 1.7–2.5 m | seconds | Mahalanobis gate |
| Wind, gusts | 10–100 Pa | 0.8–8 m | seconds | gate; port placement |
| Vehicle airflow | hundreds of Pa at highway speed | tens of m | while moving | static-port venting |

**Fifteen states plus one, and the measurement row.** Track the slow offset as a height-datum offset $b_{\mathrm{baro}}$ in meters, a random walk whose process noise comes from a stated weather-drift rate, and append it to the fifteen-element error state of eq. (6.2). The barometer variant is therefore fifteen states plus one; the baseline stays fifteen,

$$
\delta\boldsymbol{x} = \big[\,\delta\boldsymbol{p};\;\; \delta\boldsymbol{v};\;\; \delta\boldsymbol{\theta};\;\; \delta\boldsymbol{b}_g;\;\; \delta\boldsymbol{b}_a;\;\; \delta b_{\mathrm{baro}}\,\big] \in \mathbb{R}^{16}. \tag{6.9}
$$

The barometric height of eq. (6.8) measures height, and height is the *negative* of the Down coordinate of section 1.2, so the row carries minus one on the vertical position error and plus one on the offset,

$$
\begin{gathered} h_{\mathrm{baro}} = -\boldsymbol{e}_3^{\!\top}\boldsymbol{p}^{\mathrm{n}} + b_{\mathrm{baro}} + n_{\mathrm{baro}}, \\ \boldsymbol{H}_{\mathrm{baro}} = \big[\,-\boldsymbol{e}_3^{\!\top}\;\; \boldsymbol{0}^{\!\top}\;\; \boldsymbol{0}^{\!\top}\;\; \boldsymbol{0}^{\!\top}\;\; \boldsymbol{0}^{\!\top}\;\; 1\,\big], \end{gathered} \tag{6.10}
$$

with $\boldsymbol{e}_3$ the Down axis, each $\boldsymbol{0}$ a three-vector of zeros, and $n_{\mathrm{baro}}$ the fast noise, whose variance is best measured on a still segment of the device’s own log. The row is linear and one-dimensional, so the update is the scalar case of eqs. (4.10) to (4.11), run whenever a height sample arrives on its own clock, asynchronously, as section 4.8 does for any second sensor. Initialize $b_{\mathrm{baro}}$ from the first satellite height, so that the barometer and the receiver live on one datum; that datum is then the receiver’s ellipsoid, and the mean-sea-level trap of section 6.6 applies to the fused height exactly as it did to the fix. The lever arm between the barometer and the inertial sensor is ignored here; on a handheld device it is centimeters, below the noise. Figure 6.8 shows both halves of the row at work.

![Two panels: on a real walk, the barometric height beside the satellite height with its reported vertical accuracy band and the fused height, unscored because the reference is planar; on one synthetic exact-truth run through a shaded satellite outage, the signed height error of the fifteen-state baseline, whose uncertainty band widens through the outage until the fixes return, and of the barometer-aided filter, whose band stays bounded, above the offset estimate held flat through the outage and converging onto the injected drift once fixes return, beside a strip pairing all twenty-five runs by mean height error inside the outage](../img/06_baro.svg)

**Figure 6.8.** What the barometer buys. (a) A real walk: the barometric height, aligned to the satellite height by one median offset, beside the satellite height with its reported vertical accuracy and the fused height. The pedestrian reference is planar, so this panel compares sensors and is not scored, including the level change of about six meters it shows. (b) One exact-truth run through a satellite outage, shaded, where the rug of fix times along the top breaks off. Top: the signed height error of the fifteen-state baseline and of the barometer-aided filter, each with its reported one-sigma band. Inside the outage the baseline’s error arcs away and its band widens through the gap, past the axis, until the fixes return, while the aided band stays bounded. Beneath: the offset estimate $b_{\mathrm{baro}}$ against the injected drift. It holds flat through the outage, because no fix observes it there, so the pressure transient inside the outage passes straight into the aided height as a brief dip. The estimate converges onto the drift again once the fixes return. The two brief pressure transients are shaded and are not modelled by the filter. A strip beside (b) pairs all twenty-five runs by their mean absolute height error inside the outage; the barometer-aided filter is lower in twenty. Panel (a) is real ULISS pedestrian data; panel (b) is synthetic, with barometer noise taken from the real part and an assumed datum drift, weather trend and two pressure transients. Source: `book/figures/06_baro.py`.

Look at what makes $b_{\mathrm{baro}}$ observable, because it is the chapter’s opening argument one level down. The satellite vertical measures $-\boldsymbol{e}_3^{\!\top}\boldsymbol{p}^{\mathrm{n}}$ with meters of noise but no drift; the barometer measures the same quantity plus $b_{\mathrm{baro}}$ with a few decimeters of noise and a slow drift. The difference between the two is the offset, so while fixes arrive the filter learns it from their long-run average and takes the short-run shape of the height from the barometer, a complementary pair exactly like the inertial and satellite streams. When the fixes stop, the offset is no longer observable, but it only moves at the weather rate, so the vertical error grows by meters per hour instead of with the square of time. The simpler alternative is to capture the offset once, at the first vertical fix or at a known floor, and fuse the barometer as a relative height [273]. That works for minutes and fails over hours, as the weather moves; the state is the version that survives a long session.

**In practice.** Check the white-noise assumption before fusing the raw stream. Barometer noise can be correlated over a few samples [273], and fusing correlated samples as if they were independent makes the filter over-trust the barometer, the same failure section 6.7 named for correlated fixes. The test is the innovation sequence itself: an average NIS near one says the variance is right, not that successive samples are independent, so also look at the innovations’ correlation over a few samples of lag. Where that correlation is clearly nonzero, low-pass the height and fuse it at a few samples per second instead. Gate each height on its normalized innovation exactly as that section gates a fix, with one degree of freedom. A door or a gust arrives as a jump the prediction cannot explain; reject it, or inflate $\boldsymbol{R}$ while the pressure is changing faster than the platform can plausibly climb. And when the satellite fixes stop, the offset argument above makes the barometer the sensor that holds the vertical through the outage section 6.9 coasts through.

**What it buys, and what it does not.** What it buys, once its offset has settled, is a steadier and tighter vertical. Scoring that needs exact three-dimensional truth, and the pedestrian reference is planar (section 6.11), so the score comes from the simulation engine and the real walk can only show the barometer, not grade it; fig. 6.8 draws both, and the runs below carry the numbers. What it does not buy is anything horizontal, to first order. The row in eq. (6.10) has zeros in every horizontal column, so a horizontal correction can arise only through the covariance between the vertical and the horizontal states, and that coupling is weak for the reason section 6.6 gave: tilt feeds the horizontal channel, not the vertical. The measurement agrees: with fixes arriving the horizontal does not move measurably, and through a satellite outage the runs below find no horizontal effect they can establish either way. So expect no horizontal gain, and still check the horizontal through an outage on your own platform rather than assume it is untouched. The one inertial state the barometer does sharpen is the one section 6.2.1 already found observable whenever height is measured, the accelerometer bias along gravity, now seen through a far quieter height.

## The Barometer on the Benchmark Runs and on a Real Walk

> **Result: What the barometer did on the exact-truth runs**
>
> Vertical error over twenty-five runs: median $0.52$ to $0.34\,\mathrm{m}$, ninetieth percentile $1.23$ to $0.91\,\mathrm{m}$. Inside a sixteen-second satellite outage: median $1.13$ to $0.53\,\mathrm{m}$, ninetieth percentile $2.58$ to $1.29\,\mathrm{m}$, better in $20$ of $25$ runs. No horizontal effect established. Cache `06_baro.npz`.

The synthetic barometer uses noise taken from the real pedestrian part. Its datum drifts as an assumed random walk, plus a steady weather trend of thirty pascals per hour and two door-like pressure transients. The filter models only the random walk, so the trend and the transients are errors it was not told about. On the twenty-five exact-truth runs the case study scores (section 6.11), the barometer moves the vertical error from a median of $0.52\,\mathrm{m}$ and a ninetieth percentile of $1.23\,\mathrm{m}$ to $0.34\,\mathrm{m}$ and $0.91\,\mathrm{m}$. The same seeds run for five minutes instead of ninety seconds do better, $0.51$ and $1.28\,\mathrm{m}$ falling to $0.32$ and $0.78\,\mathrm{m}$, consistent with an offset state that needs time to average in. The benefit does need that time: in a smaller trial of one-minute runs the median reversed, the barometer doing worse because its offset had not yet settled, so read these numbers as a statement about sessions of ninety seconds and longer. The synthetic runs also fuse every barometer sample ungated, so a pressure transient passes straight into the aided height as a brief dip (fig. 6.8), the case the gate of the practice paragraph above exists for. The filter’s reported vertical uncertainty shrinks with the error, its median from $0.96$ to $0.64\,\mathrm{m}$. It stays on the conservative side: the vertical NEES is $0.60$ without the barometer and $0.65$ with it, both below the expected value of one. The horizontal percentiles move by about half a centimeter at most, a median of $0.976\,\mathrm{m}$ without the barometer and $0.981\,\mathrm{m}$ with it, and a ninetieth percentile of $1.668$ and $1.665\,\mathrm{m}$.

A second pass over the same twenty-five runs withholds the satellite fixes for sixteen seconds, a window that also contains one of the pressure transients, and scores only inside it. There the barometer does its main job. The vertical error’s median falls from $1.13$ to $0.53\,\mathrm{m}$ and its ninetieth percentile from $2.58$ to $1.29\,\mathrm{m}$. At the last sample of the outage the median run is $0.33\,\mathrm{m}$ off in height, against $2.12\,\mathrm{m}$ without the barometer, and $20$ of the $25$ runs do better. The covariance follows: the barometer-aided vertical NEES is $1.03$, consistent, where the baseline’s $0.46$ is conservative. The horizontal is not helped, and no horizontal effect of the barometer inside the outage is established in this run set. The aided run is horizontally worse in $16$ of $25$ runs, by a paired median of $0.47\,\mathrm{m}$ and by $17.5\,\mathrm{m}$ in the single worst run. A paired sign test on those runs gives $p = 0.23$, and a bootstrap 95 percent interval on the paired median, from $-0.66$ to $+1.21\,\mathrm{m}$, includes zero, so this is a count to report, not an effect to explain. Outside outages the median per-run horizontal difference is under a millimeter.

On the real ULISS walk nothing scores height, so its barometer, a BMP280 [93], is shown rather than graded. Its raw noise is $4.71\,\mathrm{Pa}$, about $0.39\,\mathrm{m}$ of height. Converted through the standard atmosphere, its height sits a median $84.6\,\mathrm{m}$ from the receiver’s ellipsoidal height, a mix of the geoid separation, the day’s weather and the part’s own absolute offset (table 6.2) that one number cannot split, and the reason the offset has to be a state rather than a constant from a table. With that one constant removed, the two still disagree by a standard deviation of $4.10\,\mathrm{m}$, with absolute differences of $2.14\,\mathrm{m}$ at the median and $6.66\,\mathrm{m}$ at the ninetieth percentile, against a receiver-reported vertical accuracy whose median is $1.77\,\mathrm{m}$. The record also holds a level change of about $6\,\mathrm{m}$ near $258\,\mathrm{s}$ that the planar foot reference cannot confirm. In the filter, the fused height’s one-second jitter falls from $0.39\,\mathrm{m}$ without the barometer to $0.22\,\mathrm{m}$ with it; that first figure is the baseline filter’s own and equals the raw pressure noise above only by coincidence. Its reported uncertainty falls from $0.85$ to $0.34\,\mathrm{m}$. The average NIS of the accepted height updates is $1.02$ against its expected $1$, and the one-degree-of-freedom gate at $10.83$ rejects $55$ of $17{,}355$ samples. Over the record the offset estimate moves by $2.75\,\mathrm{m}$; with no vertical truth, that is the filter’s reading of the drift, not a measurement of it. The fused height also sits further from the satellite height, a standard deviation of $4.18\,\mathrm{m}$ against $1.76\,\mathrm{m}$ without the barometer, which is a disagreement between two sensors, not an error, since neither is truth. One honest loose end: on this single record the horizontal median moves from $5.76$ to $5.41\,\mathrm{m}$ and the ninetieth percentile from $21.20$ to $20.60\,\mathrm{m}$. It is one record with no spread to compare against, the exact-truth runs show no horizontal change, and this experiment does not isolate a cause, so read it as a single observation, not as a horizontal benefit. Source: committed caches `06_baro.npz` and `06_baro_real.npz`.

> **Code Pointer: The barometer row in `nvmt`**
>
> `BaroAidedEKF` (`book/code/sim/baro.py`) subclasses the fifteen-state filter, adds the offset state of eq. (6.9), converts pressure by eq. (6.8) and fuses eq. (6.10), seeding the offset from the first satellite height. The baseline class is untouched, so the no-barometer arm reproduces the case study’s vertical percentiles exactly. Experiment: `book/code/06_baro.py`.

> **Rule of thumb**
>
> Add the barometer when height is part of the answer: floors in a building, stacked roads and overpasses, a drone’s altitude, or a long satellite outage. Leave it out when the product only reports a horizontal position, because it does not improve that number. And never trust its absolute height; trust its changes, and let the satellite fixes carry the offset.

## References

[93] Hanyuan Fu. Pedestrian inertial navigation dataset with wearable sensor. Dataset, version 2.1, Recherche Data Gouv (Université Gustave Eiffel), 2023. <https://doi.org/10.57745/ZCBIIB>

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[111] Paul D. Groves. Navigation using inertial sensors [Tutorial]. *IEEE Aerospace and Electronic Systems Magazine*, 30(2):42–69, 2015. doi: [10.1109/MAES.2014.130191](https://doi.org/10.1109/MAES.2014.130191).

[208] Ajaykumar Manivannan, Wei Chien Benny Chin, Alain Barrat, and Roland Bouffanais. On the challenges and potential of using barometric sensors to track human activity. *Sensors*, 20(23):6786, 2020. doi: [10.3390/s20236786](https://doi.org/10.3390/s20236786).

[229] National Oceanic and Atmospheric Administration, National Aeronautics and Space Administration, and United States Air Force. U.S. standard atmosphere, 1976. Technical Report NOAA-S/T 76-1562, U.S. Government Printing Office, Washington, DC, 1976. Also issued as NASA-TM-X-74335.

[273] Angelo Maria Sabatini and Vincenzo Genovese. A sensor fusion method for tracking vertical velocity and height based on inertial and barometric altimeter measurements. *Sensors*, 14(8):13324–13347, 2014. doi: [10.3390/s140813324](https://doi.org/10.3390/s140813324).

[348] Hao Xia, Xiaogang Wang, Yanyou Qiao, Jun Jian, and Yuanfei Chang. Using multiple barometers to detect the floor location of smart phones with built-in barometric sensors for indoor positioning. *Sensors*, 15(4):7857–7877, 2015. doi: [10.3390/s150407857](https://doi.org/10.3390/s150407857).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "Barometric Height: A Second Aid for the Vertical Channel", Section 6.8 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/barometric-height/

```bibtex
@incollection{mohamed2026nvmt-6-8-barometric-height,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{Barometric Height: A Second Aid for the Vertical Channel}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {6},
  pages     = {234--239},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/barometric-height/}
}
```

## For AI agents

- What this is: Section 6.8 of Chapter 6, Outdoor Tracking: Fusing IMU and GPS, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/barometric-height/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch06-outdoor-tracking/barometric-height/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/sim/baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/baro.py), [book/code/06_baro.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_baro.py), [book/code/sim/metrics.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/sim/metrics.py), [book/code/06_outage_gating.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/06_outage_gating.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
