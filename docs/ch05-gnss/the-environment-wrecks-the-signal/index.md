# 5.6 The Environment Wrecks the Signal

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 5, GNSS: The Signal from Space. Printed pages 194 to 200.  
Web page: <https://abduallahmohamed.com/nvmt/ch05-gnss/the-environment-wrecks-the-signal/>

> **Key Idea**
>
> Each place changes the error differently: open sky is clean, cities block and reflect, trees weaken every signal, water mirrors them. A blocked satellite seen only by reflection reads too long, a bias rather than noise. Weather and device heat matter far less.

Everything so far has assumed a clear view of the sky: a clean signal, direct paths, small errors, a fix that comes fast. The real world removes satellites, reflects them, and attenuates them, and it does so differently in each kind of place. This section walks the environments a device actually lives in. Each one gets the same three questions: what is the physical mechanism, what does it do to the signal, and what does it do to the error statistics. That last question is the one the next section builds on. Two cross-cutting factors, the weather and the device’s own heat, close the section; they are conditions rather than places, so each gets a straight verdict instead of the three-question treatment.

## 5.6.1 Open sky: the baseline

On open ground, a rooftop, or a highway, the antenna sees most of the sky. Satellites are spread from horizon to horizon, their signals arrive directly, and the geometry is strong. This is where a receiver meets its data sheet: errors of a few meters, and a residual that, after the corrections of the previous sections, is close to well-behaved symmetric noise. Everything below is a departure from this baseline.

## 5.6.2 Suburban: partial obstruction

Houses, low buildings, and street furniture block part of the sky and reflect part of what they do not block. Enough satellites usually remain for a fix, but the mix of direct and reflected signals is messy. One smartphone positioning study measured about 0.7 m of error in a suburban static test, several times the roughly 0.2 m it saw in open sky, and several meters again once the phone was moving through denser surroundings, precisely because the suburban blend of direct and reflected signals lacks the clean geometry of open ground.[294]

## 5.6.3 Urban: the ordinary city

Between the suburb and the canyon sits the ordinary city, the mid-rise streets most people actually navigate. The mechanism is partial, intermittent obstruction rather than the canyon’s near-total walling. Buildings a few stories tall line both sides, but the streets are wide enough that a decent slice of sky stays open overhead, and the skyline changes as you move, so satellites are blocked and revealed block by block.

The effect on the signal is a running mix of clean direct signals, reflected copies off glass and stone, and the occasional satellite seen only by its reflection. Enough satellites almost always remain for a fix, and the geometry stays workable, but multipath is routine and a full non-line-of-sight (NLOS) reflection turns up now and then rather than constantly.

The effect on the statistics is the telling part. The median error grows to several meters, worse than the suburb, and the tail starts to fatten as the occasional non-line-of-sight excursion drags individual fixes out to ten meters or more. It is not yet the heavy, one-signed tail of the canyon, but it is where the clean Gaussian picture of open sky first visibly cracks.[377]

## 5.6.4 Urban canyon: multipath and NLOS

> **Key Idea**
>
> Tall buildings leave a strip of sky along the street, so the fix is weakest across it. Each sidewalk sees a different half of the sky and different reflections, so where you stand sets the bias, which a building model can exploit.

Tall buildings on both sides are the hard case, and they cause two distinct problems that are worth separating. *Multipath* is when a reflected copy of a signal arrives alongside the direct one and distorts the measurement. *NLOS* reception is worse: the direct signal is blocked entirely and only a reflection reaches the antenna, so the receiver measures a path that is unambiguously too long. NLOS is the dangerous one, because it does not scatter error around the truth, it adds a one-signed bias, and in a deep canyon that per-satellite range bias can exceed 100 m.[377] On top of that, the buildings leave only a narrow strip of sky, so the surviving satellites are clustered, the geometry is poor, and the error is amplified further, a point section 5.7 makes precise. Figure 5.4 draws both cases at a single receiver: one satellite arriving directly with a reflected copy of itself alongside, and a second one blocked outright, reaching the antenna only by a bounce off the facade opposite.

![In an urban canyon a receiver sees a direct signal, a reflected copy of it (multipath), and for a blocked satellite only the reflection (NLOS), whose longer path reads as a positive range error](../img/05_multipath.svg)

**Figure 5.4.** Multipath and NLOS in an urban canyon. A reflected copy of a signal (multipath) distorts the measurement; a blocked satellite seen only by its reflection (NLOS) is measured on a path that is always longer than the true range, so it biases the pseudorange in one direction. This one-signedness is why the errors of section 5.7 are not zero-mean. Source: `book/figures/05_multipath.py`.

> **Warning: Multipath biases the range, it does not just add noise**
>
> Widening the measurement covariance for a bad environment is the wrong model. An NLOS path is always longer than the direct one, so its error has a sign, not just a spread; multipath alongside a direct signal errs either way but follows the reflector’s geometry, not white noise. A symmetric covariance around a biased measurement still centers on the wrong value, so a plain Kalman filter downstream will be confidently wrong.

Two buildings do more than reflect and block. They make the error depend on exactly where you stand between them, and that is the part of the canyon worth developing, because it turns the canyon from merely noisy into predictably biased.

Start with the sky. The two facades wall off the cross-street directions and leave a strip of open sky running along the street. A satellite whose line of sight runs along the street can reach the antenna directly; one across the street is blocked. The surviving direct satellites are therefore clustered along a single axis, which is why the fix is pinned far better along the street than across it. Cross-street error dominates in an urban canyon, and it does so for a geometric reason rather than a receiver-quality one.[330]

Now pick a side. A pedestrian on the right sidewalk hugs the right building, which subtends a large angle and blocks a wide wedge of the right-hand sky up to a high elevation. The building across the street is farther away, subtends less, and leaves more of the left-hand sky visible directly. The reflections tell the mirror-image story: the non-line-of-sight copies that reach a right-side receiver bounce off the facade across the street, carrying satellites the near building blocks. Cross to the left sidewalk and both halves swap. Each side of one street sees a different half of the sky directly and a different set of reflected satellites, so the same constellation overhead produces a different, one-signed pull on each side.[109, 132] Figure 5.5 draws the two sides together.

![The two sides of a street are not the same. Looking along a canyon, the buildings leave only a strip of sky overhead, so direct satellites survive mainly along the street and the fix is weakest across it.](../img/05_canyon_asymmetry.svg)

**Figure 5.5.** The two sides of a street are not the same. Looking along a canyon, the buildings leave only a strip of sky overhead, so direct satellites survive mainly along the street and the fix is weakest across it. A receiver on each sidewalk sees a different half of the sky directly and picks up non-line-of-sight reflections off the opposite facade, so the same constellation pulls the two sides in different directions. This position dependence is the error signature a three-dimensional building model exploits. Source: `book/figures/05_canyon_asymmetry.py`.

How large is the raw error this leaves? In a dense canyon a consumer receiver can average tens of meters of horizontal position error, the fix-level figure rather than the per-satellite range bias above, with worst cases past ninety, enough that a raw fix often cannot even tell which side of the street it is on.[341] That gap is exactly what the position dependence lets you close. Because a three-dimensional model of the buildings predicts which satellites should be visible from each candidate spot, comparing that prediction against the satellites actually received pins down which side of the street the receiver is on, the very direction conventional positioning handles worst. That is the idea behind shadow matching, and it is why serious urban receivers increasingly carry a building model.[330] Section 12.2.1 picks the idea up where it is hardest, at a device’s very first estimate, when there is not yet any trajectory to tell the two pavements apart.

## 5.6.5 Under trees: attenuation and scatter

A park with open sky behaves like open ground. Add a tree canopy and the mechanism changes. Leaves, branches, and trunks absorb and scatter the L-band signal, so instead of cleanly blocking a few satellites the canopy weakens all of them at once and sprays diffuse multipath from many small reflectors.

The effect on the signal is a broad drop in carrier-to-noise ratio rather than a sharp horizon cutoff. The canopy weakens every satellite at once instead of cleanly cutting a few, and denser or wetter foliage weakens them more, since water absorbs energy at these frequencies. Weak, attenuated signals are exactly the ones a receiver struggles to hold, so measurement noise climbs across every satellite at once rather than on a chosen few.

The effect on the statistics differs from the canyon’s, and the difference matters. Canopy multipath comes from many small scatterers rather than one dominant facade, so it widens the error and fattens the tail without imposing the canyon’s single hard one-signed bias: the distribution stays closer to zero-mean but far heavier-tailed than open sky. Two levers may help. A second civil frequency may recover some of the accuracy a single frequency loses under canopy, and so may a longer observation, though ten minutes was not enough for sub-meter accuracy under canopy.[177]

## 5.6.6 Near water: specular reflection

A calm water surface is close to a perfect mirror for the L-band signal, and that changes the character of the multipath. Instead of the canyon’s reflections off vertical facades, or the canopy’s diffuse scatter, water reflects coherently from below: a strong, clean copy of each signal arrives from the surface just behind the direct one.

The effect on the signal is sharply elevation-dependent. A satellite low over the water reflects at a grazing angle, where almost all of its energy survives the bounce, so the reflected copy rivals the direct one. A satellite high overhead reflects far more weakly. The low satellites, already the multipath-prone ones, are therefore the worst offenders over water, which is why an elevation mask is the first thing that helps.

The effect on the statistics is a strong, coherent, meter-level code error that will not average away.[110] Because the reflection geometry drifts as the platform rocks and the surface moves, the error is time-varying and biased rather than zero-mean, the same non-Gaussian signature the next section formalizes. Open commercial-safe data over water is scarce, so the book states the pattern qualitatively rather than pinning a single number.

The environments so far are all about where the antenna sits: what blocks its sky and what reflects into it. Two more factors deserve a straight answer, because they come up constantly and are half myth. One is the weather; the other is the heat of the device itself.

## 5.6.7 Weather: mostly a myth, with one real exception

The first thing to say about weather is a myth-buster. Rain does not attenuate the GNSS signal in any way that matters. At the L-band frequencies GNSS uses, roughly 1.1 to 1.6 GHz, rain and cloud cause negligible attenuation; the heavy rain fade people know from satellite television only sets in at the far higher frequencies those services use.[153] A downpour that soaks the device does not weaken the satellites it hears.

What weather does change is the atmosphere the signal crosses. The neutral lower atmosphere, the troposphere, delays the signal, and that delay is a genuine meters-level error: about two and a half meters straight up, and several times that toward the horizon where the signal takes a long slant through the air.[110] Most of it, the dry hydrostatic part, is large but smooth and well modeled from surface pressure. The awkward part is the wet delay from water vapor: smaller, a few tens of centimeters overhead, but variable and hard to predict. Weather is what moves the wet delay. A humid day, and especially the sharp water-vapor gradient at the leading edge of a storm front, is where the standard model leaves its largest residual.[110]

So the honest version is this. Rain will not cost you signal, but the water vapor that weather carries perturbs the tropospheric delay by decimeters, mostly in the vertical channel and mostly when the weather is changing fast. It is a real effect and a small one, well below the meters-to-tens that geometry and multipath impose in the earlier subsections.

## 5.6.8 The device itself: does self-heating matter?

The last factor is the one the device carries with it: its own heat. A phone or module running hard warms up, and it is fair to ask whether that heat degrades its own GNSS. The honest answer is that it does, a little, through real physical mechanisms, but it is a second-order effect that rarely dominates.

The genuine mechanisms live in the front end. An antenna’s resonant frequency drifts with temperature, because the dielectric it is built on changes with heat, so a hot patch antenna can sit slightly off the band it was tuned for and give up a little gain. The low-noise amplifier just behind it also degrades as it warms: its noise figure rises and its gain drifts, and because that first amplifier sets the whole receiver’s noise floor, a warmer front end hears the satellites a touch less clearly. The thermal noise floor itself climbs with temperature too, though only by a few tenths of a decibel across any swing a device actually reaches. Each of these shaves a little carrier-to-noise ratio; none rewrites the error budget the way a building does.

The larger heat-related effect on a phone is indirect, and worth separating from the physics above so it is not overclaimed. Sustained load makes a phone hot, and a hot phone throttles to protect itself and to save power, which can include duty cycling the GNSS receiver: powering it down between fixes. That wrecks carrier-phase continuity, the precise measurement high-accuracy methods depend on, far more than it touches an ordinary meters-level code fix.[177, 294] But that is a power and thermal-management decision, not heat detuning the antenna directly.

The verdict is therefore qualified. Self-heating is a real environmental factor, and naming its mechanisms is worthwhile, but it sits at the bottom of the list. For the meters-level fix this chapter conditions, geometry, multipath, and the atmosphere outweigh it by orders of magnitude. It matters most for high-precision, carrier-phase work, and even there the dominant path is the receiver duty cycling under thermal and power pressure, not the antenna warming by a few degrees.

## References

[109] Paul D. Groves. Shadow matching: A new GNSS positioning technique for urban canyons. *Journal of Navigation*, 64(3):417–430, 2011. doi: [10.1017/S0373463311000087](https://doi.org/10.1017/S0373463311000087).

[110] Paul D. Groves. *Principles of GNSS, Inertial, and Multisensor Integrated Navigation Systems*. Artech House, Boston, MA, 2nd edition, 2013. ISBN 978-1-60807-005-3.

[132] Li-Ta Hsu. Analysis and modeling GPS NLOS effect in highly urbanized area. *GPS Solutions*, 22(1):7, 2018. doi: [10.1007/s10291-017-0667-9](https://doi.org/10.1007/s10291-017-0667-9).

[153] Elliott D. Kaplan and Christopher J. Hegarty, editors. *Understanding GPS/GNSS: Principles and Applications*. Artech House, Boston, MA, 3rd edition, 2017. ISBN 978-1-63081-058-0.

[177] Taeyoon Lee, Pete Bettinger, Krista Merry, and Chris Cieszewski. The effects of nearby trees on the positional accuracy of GNSS receivers in a forest environment. *PLOS ONE*, 18:e0283090, 2023. doi: [10.1371/journal.pone.0283090](https://doi.org/10.1371/journal.pone.0283090).

[294] Ganga Shinghal and Sunil Bisnath. Conditioning and PPP processing of smartphone GNSS measurements in realistic environments. *Satellite Navigation*, 2(1):10, 2021. doi: [10.1186/s43020-021-00042-2](https://doi.org/10.1186/s43020-021-00042-2).

[330] Lei Wang, Paul D. Groves, and Marek K. Ziebart. Smartphone shadow matching for better cross-street GNSS positioning in urban environments. *Journal of Navigation*, 68(3):411–433, 2015. doi: [10.1017/S0373463314000836](https://doi.org/10.1017/S0373463314000836).

[341] Duojie Weng, Wu Chen, Mengyu Ding, Simin Liu, and Jingxian Wang. Sidewalk matching: A smartphone-based GNSS positioning technique for pedestrians in urban canyons. *Satellite Navigation*, 6(1):4, 2025. doi: [10.1186/s43020-025-00159-8](https://doi.org/10.1186/s43020-025-00159-8).

[377] Ni Zhu, Juliette Marais, David Bétaille, and Marion Berbineau. GNSS position integrity in urban environments: A review of literature. *IEEE Transactions on Intelligent Transportation Systems*, 19(9):2762–2778, 2018. doi: [10.1109/TITS.2017.2766768](https://doi.org/10.1109/TITS.2017.2766768).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Environment Wrecks the Signal", Section 5.6 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch05-gnss/the-environment-wrecks-the-signal/

```bibtex
@incollection{mohamed2026nvmt-5-6-the-environment-wrecks-the-signal,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Environment Wrecks the Signal}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {5},
  pages     = {194--200},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch05-gnss/the-environment-wrecks-the-signal/}
}
```

## For AI agents

- What this is: Section 5.6 of Chapter 5, GNSS: The Signal from Space, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch05-gnss/the-environment-wrecks-the-signal/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch05-gnss/the-environment-wrecks-the-signal/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/05_pseudorange_solve.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/05_pseudorange_solve.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
