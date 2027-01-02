# 1.6 The Magnetometer

From *The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems* by Abduallah Mohamed and Christian Claudel (2026), Chapter 1, Inside the IMU. Printed pages 35 to 46.  
Web page: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-magnetometer/>

> **Key Idea**
>
> A magnetometer reads the local field vector, hoping Earth’s field dominates and supplies the absolute heading the gyroscope lacks. Its worst errors sit in the surroundings, not the chip: calibrate what is rigidly attached, and detect and reject the rest.

## 1.6.1 How It Actually Works: Magnetoresistive and Hall-Effect Sensing

A magnetometer measures the local magnetic field vector. The hope is that this vector is dominated by Earth’s field, which points roughly toward magnetic north and gives an absolute heading reference the gyroscope lacks. Two sensing technologies dominate MEMS parts. *Anisotropic magnetoresistive* (AMR) sensors use a thin ferromagnetic film whose electrical resistance changes with the field direction; they are sensitive and low-noise. *Hall-effect* sensors measure the voltage a field induces across a current-carrying semiconductor; they are cheaper and more robust but noisier. Either way the output is a three-axis field vector, in microtesla ($\mu\mathrm{T}$) or gauss.

The trouble is scale. Earth’s field is only about $25$ to $65\,\mu\mathrm{T}$ depending on location. That is a whisper next to the fields thrown off by a nearby speaker magnet, a DC motor, a steel beam, or the current in the device’s own circuit board. The model to keep in mind is

$$
\tilde{\boldsymbol{m}} = \boldsymbol{A}_\mathrm{soft}\,\boldsymbol{m}_\mathrm{E} + \boldsymbol{b}_\mathrm{hard} + \boldsymbol{d}(t) + \boldsymbol{n}_m, \tag{1.14}
$$

where $\boldsymbol{m}_\mathrm{E}$ is the Earth field we actually want, $\boldsymbol{b}_\mathrm{hard}$ is a hard-iron offset, $\boldsymbol{A}_\mathrm{soft}$ is a soft-iron distortion, $\boldsymbol{d}(t)$ is time-varying environmental interference, and $\boldsymbol{n}_m$ is sensor noise. Notice that unlike the accelerometer and gyroscope, the dominant magnetometer errors are usually *not* in the chip; they are in the environment the chip is sitting in.

## 1.6.2 Reading the Magnetometer: The Field Vector in the Body Frame

The magnetometer reports a vector, not a scalar, and the fastest way to build intuition is to ask where that vector points. In a clean environment it points along Earth’s field $\boldsymbol{m}_\mathrm{E}$, which has a fixed direction in the navigation frame: it aims toward magnetic north and tilts into the ground by the local *inclination*, or dip, angle. Two things about that direction surprise people. The field is not horizontal. Across the mid-northern latitudes it dips steeply downward, so most of Earth’s field sits on the vertical axis, not the horizontal one a compass uses. And the reading is a full three-axis vector at every instant, so the sensor is never merely answering “which way is north.”

**At rest: the reading points along Earth’s field.** Lay the device flat and level with its front pointing magnetic north. The horizontal part of the field lands on the forward axis and the downward dip on the Down axis, so in FRD the reading is

$$
\tilde{\boldsymbol{m}} \approx \boldsymbol{C}_{\mathrm{n}}^{\mathrm{b}}\,\boldsymbol{m}_\mathrm{E}^{\mathrm{n}}, \qquad \boldsymbol{m}_\mathrm{E}^{\mathrm{n}} = (B_\mathrm{H},\,0,\,B_\mathrm{V}), \tag{1.15}
$$

with $B_\mathrm{H}$ the horizontal (north) component, $B_\mathrm{V}$ the vertical (down) component, and $\boldsymbol{C}_{\mathrm{n}}^{\mathrm{b}}$ the rotation that carries the navigation frame into the body frame. In the northern hemisphere $B_\mathrm{V}$ is positive, so the Down axis reads a real, often dominant, downward field. This is the magnetometer’s version of the accelerometer’s at-rest check: a level, clean magnetometer facing north reads a positive forward component, near zero on the right axis, and a positive Down component.

**Rotate the device: the vector sweeps the body frame.** Now turn the device in place. The physical field has not changed, so by eq. (1.15) the *same* vector simply re-expresses itself in the moving body axes (fig. 1.15). Yaw the level device to face east and magnetic north swings onto the left side, so the horizontal component now reads on the $-y$ axis; face south and it lands on $-x$; face west, $+y$. Through every one of those level yaws the Down component stays put on $+z$, because a level yaw does not tip the vertical field. Tilt the device and the vertical part redistributes too. The picture to keep is that the tip of the reading traces a sphere of fixed radius as you rotate through all orientations, and that radius is the local field strength. That is exactly the geometry the calibration in section 1.6.5 exploits, and the norm check there is just the statement that the radius should not change no matter how you turn.

![Earth’s field vector on the device (north and dipped down by inclination I) sweeping the FRD body axes as the device yaws, tip on a sphere of radius F](../img/01_mag_field_vector.svg)

**Figure 1.15.** What a magnetometer reads: Earth’s field vector in the body frame. Level and facing north, the field lands on the forward axis (its horizontal part) and the Down axis (its downward dip). Yaw the device and the same physical vector sweeps onto different body axes while its length, the local field strength, stays fixed. Rotating through all orientations traces the sphere that section 1.6.5 fits. Source: `book/figures/01_mag_field_vector.py`.

**Rotate about each axis: two components trade, one holds, the length never moves.** The sweep becomes precise when you rotate about a single body axis at a time. Write the reading as $\tilde{\boldsymbol{m}}^{\mathrm{b}} = \boldsymbol{C}_{\mathrm{n}}^{\mathrm{b}}(\theta)\, \boldsymbol{m}_\mathrm{E}^{\mathrm{n}}$: turning the device changes only the rotation $\boldsymbol{C}_{\mathrm{n}}^{\mathrm{b}}(\theta)$, so the three measured components are the one fixed world vector re-resolved onto the moving axes. A rotation about a body axis leaves *that* axis’s component untouched and rotates the other two into each other, a sine-and-cosine trade that keeps the length $\lVert\tilde{\boldsymbol{m}}\rVert$ fixed (fig. 1.16). Start level and facing north, so that $\tilde{\boldsymbol{m}}^{\mathrm{b}} = (B_\mathrm{H},\,0,\,B_\mathrm{V})$, and work through the three FRD axes:

- **Roll** about $+x$ (forward): the forward component holds at $B_\mathrm{H}$, while the right and Down components trade. The downward field bleeds onto the right axis as $B_\mathrm{V}\sin\phi$ and off the Down axis as $B_\mathrm{V}\cos\phi$.
- **Pitch** about $+y$ (right): the right component holds (at $0$ from this start), while the forward and Down components trade in the $x$–$z$ plane, $B_\mathrm{H}\cos\theta - B_\mathrm{V}\sin\theta$ on $x$ and $B_\mathrm{H}\sin\theta + B_\mathrm{V}\cos\theta$ on $z$.
- **Yaw** about $+z$ (down): the Down component holds at $B_\mathrm{V}$, while the forward and right components trade. The horizontal north field swings from $+x$ onto $-y$ as you yaw the nose right, $x = B_\mathrm{H}\cos\psi$ and $y = -B_\mathrm{H}\sin\psi$.

So two of the three channels move on every turn and the third, the one on the rotation axis, sits still, yet the magnitude does not budge: it is the same physical field the whole time. This is the mirror of the accelerometer doublet and the gyroscope rate step. There the signal appears only while the device moves; here every component is live the instant the field is not aligned with an axis, and a steady rotation writes clean sinusoids rather than a flat step, because the magnetometer measures a static field directly, not a rate.

![Magnetometer components vs time as the device turns: about each axis one component holds and the other two trade sinusoidally, while the field magnitude stays constant](../img/01_mag_signals.svg)

**Figure 1.16.** The magnetometer through two rotations (FRD body axes). *A full yaw* (about the Down axis) holds the Down component fixed while the forward and right components trade as sinusoids a quarter turn apart. *A full roll* (about the forward axis) instead holds the forward component fixed while the right and Down components trade. In both, the component on the rotation axis stays put, the other two swap, and the field magnitude $\lVert\tilde{\boldsymbol{m}}\rVert$ (top) never moves: it is one fixed field seen from a turning frame. Illustrative synthetic signals (a clean injected Earth field passed through modeled magnetometer noise), not a recorded log. Source: `book/figures/01_mag_signals.py`.

> **Field Note: The field points down, by hemisphere**
>
> Earth’s field dips by the local inclination, from $0^\circ$ at the magnetic equator to near $\pm 90^\circ$ at the poles: around $69^\circ$ in Seattle [59], so the horizontal part a compass reads is only about a third of the total. The vertical part points *down* in the northern hemisphere and *up* in the southern, so the Down-axis sign flips across the magnetic equator.

## 1.6.3 Heading from the Magnetometer: What It Gives, Where It Fails

The reason anyone reaches for a magnetometer is heading, so it is worth being precise about what the sensor gives you directly and where that gift runs out. None of what follows is the full orientation estimate. That fusion, blending the magnetometer with the gyroscope and accelerometer, is an estimation problem chapter 4 takes up. This is the narrower question of what a single clean magnetometer reading can and cannot tell you about which way you face.

**Heading lives in the horizontal components.** A compass heading is an angle in the horizontal plane, so it comes from the horizontal part of the field, not the whole vector. Take the level, north-facing start of eq. (1.15) and yaw the device to a heading $\psi$ (nose swung right of north, the positive sense of section 1.4.2). The north-pointing horizontal field $B_\mathrm{H}$ resolves onto the forward and right axes exactly as the yaw bullet of section 1.6.2 gave it, $m_x = B_\mathrm{H}\cos\psi$ and $m_y = -B_\mathrm{H}\sin\psi$, so the heading falls straight out of the two horizontal readings:

$$
\psi = \mathrm{atan2}\!\left(-m_y,\; m_x\right). \tag{1.16}
$$

That is the whole idea of a magnetic compass in one line: the horizontal field points at magnetic north, and the angle your forward axis makes with it is your heading.

**It only works level: tilt compensation.** Equation (1.16) assumes the device is level, and that assumption is fragile precisely because the field is not horizontal. At a steep dip the vertical component $B_\mathrm{V}$ is the larger share of the field, and the moment the device pitches or rolls, that big vertical component bleeds onto the horizontal body axes, exactly the roll-and-pitch trade of section 1.6.2. Feeding those contaminated components into eq. (1.16) yields a heading that swings with tilt rather than with true turning. The fix is to rotate the measured field back to level first, using the roll and pitch the accelerometer supplies, and only then take the horizontal components. This is *tilt compensation*, and it makes the magnetometer’s heading depend on the accelerometer’s attitude. Where that attitude comes from, and how the two sensors are blended so the dependence is principled rather than fragile, is the orientation-estimation problem of chapter 4. The point here is only that a raw magnetometer alone gives a trustworthy heading solely when it is level; off level, it needs help.

**Magnetic north is not true north: declination.** Even leveled and clean, the angle eq. (1.16) returns is measured from *magnetic* north, the direction the horizontal field points, which is not the true (geographic) north a map uses. The angle between them is the *declination* $\delta$, and it varies from place to place across the globe and drifts slowly year to year as the field evolves. The same World Magnetic Model that supplies the expected field strength (section 1.6.5) returns the declination for your latitude, longitude, and date [59], and a true heading is the magnetic heading corrected by it, $\psi_\mathrm{true} = \psi + \delta$. Skip the correction and every heading carries a fixed location-dependent bias, from a few degrees across much of the mid-latitudes to far more at high latitude.

**Heading collapses toward the magnetic poles.** The deepest limit is geometric, and it follows directly from the dip. All the heading information lives in the horizontal field, whose strength is

$$
B_\mathrm{H} = F\cos I, \tag{1.17}
$$

with $F$ the total field strength and $I$ the local inclination. Near the magnetic poles the field points almost straight down, $I \to 90^\circ$, so $B_\mathrm{H} \to 0$: the very component a heading is built from vanishes, and eq. (1.16) becomes ill-conditioned. A fixed amount of sensor and interference noise on the horizontal axes then translates into a heading uncertainty that grows like $1/B_\mathrm{H} = 1/(F\cos I)$, blowing up as the dip steepens. The effect is already visible well short of the pole. At the roughly $69^\circ$ dip of the earlier Seattle field note, the horizontal share (eq. (1.17)) is already only about a third of the total field (fig. 1.17), so a magnetometer that gives crisp headings near the equator gives soft, noise-prone ones at high latitude. The opposite regime is the equator, where $I \to 0^\circ$ makes $B_\mathrm{H} \to F$ so the horizontal field is at its strongest and heading is best conditioned. The trade there is that the vertical component vanishes instead, which weakens the dip-angle consistency check of section 1.6.6 rather than the heading itself.

![Horizontal field fraction B_H/F and a heading-uncertainty proxy vs magnetic latitude: the horizontal field collapses toward the poles as inclination approaches 90 degrees, so magnetometer heading degrades with latitude](../img/01_mag_heading_degradation.svg)

**Figure 1.17.** Why magnetometer heading is a latitude-dependent gift. Heading lives entirely in the horizontal field $B_\mathrm{H} = F\cos I$, so as the inclination $I$ steepens toward the magnetic poles the horizontal share $B_\mathrm{H}/F$ collapses toward zero and a fixed horizontal noise translates into a heading uncertainty that grows like $1/B_\mathrm{H}$. Near the equator the horizontal field is strongest and heading is best conditioned; at the $\sim\!69^\circ$ dip of a city like Seattle it is already down to roughly a third of the total field. Field values are from the World Magnetic Model (WMM) [59]. Source: `book/figures/01_mag_heading_degradation.py`.

What breaks this clean picture is everything in the next subsection: a hard-iron offset shifts the whole vector, soft-iron warps the sphere into an ellipsoid, and a passing steel beam makes the length itself jump. Those disturbance signatures, and how to read them off the field, are what we turn to now.

## 1.6.4 What Goes Wrong: Hard-Iron, Soft-Iron, and Environmental Interference

The three environmental terms in eq. (1.14) have three distinct signatures, and the clean way to see them is to rotate the device through every orientation and plot the field vector. In a perfect world the tip of $\tilde{\boldsymbol{m}}$ traces a sphere centered on the origin, radius equal to the local field strength. The errors deform that sphere in characteristic ways: hard-iron and soft-iron reshape its geometry (fig. 1.20), while environmental interference shows up as a field magnitude that will not hold still (fig. 1.18).

**Hard-iron.** A permanent magnet rigidly attached to the device, such as a magnetized screw, a speaker, or a magnetized shield, adds a *constant* field in the body frame. It shifts the whole sphere off the origin by $\boldsymbol{b}_\mathrm{hard}$. This is the single largest magnetometer error in most builds, often several times Earth’s field, and it is the easiest to fix: a constant offset you can subtract once you find the sphere’s center.

**Soft-iron.** Ferromagnetic material near the sensor, a steel bracket or the battery can, does not generate its own field but *distorts* the field passing through it, and the distortion depends on orientation. It turns the sphere into an ellipsoid, tilted and stretched: the matrix $\boldsymbol{A}_\mathrm{soft}$. Fixing it requires estimating the full ellipsoid, not just a center.

**Environmental interference.** The term $\boldsymbol{d}(t)$ is everything not rigidly attached: rebar in a concrete floor, an elevator, a passing car, a laptop, a current spike when the device’s own radio transmits. It is time-varying, it does not sit still in the body frame, and it therefore cannot be calibrated out. It can only be detected and rejected. In a building it routinely swamps Earth’s field entirely. Walk a corridor and the measured heading can swing by tens of degrees between one steel doorframe and the next.

![The field magnitude lVerttildemrVert is the fastest magnetometer health check: it should stay constant no matter how the device turns or moves.](../img/01_mag_hardsoft.svg)

**Figure 1.18.** The field magnitude $\lVert\tilde{\boldsymbol{m}}\rVert$ is the fastest magnetometer health check: it should stay constant no matter how the device turns or moves. Here the raw norm (the wandering line) moves by about $10\%$ as orientation-dependent hard/soft-iron and environmental interference come and go, while a good calibration (the flat line) holds it flat to better than $0.1\%$. A norm that will not hold still is the fingerprint of a distortion you have not removed, or of interference you cannot. Source: `book/figures/01_mag_hardsoft.py`.

One robust field diagnostic falls straight out of the model: the magnitude $\lVert\tilde{\boldsymbol{m}}\rVert$ should equal the known local field strength and stay constant no matter how you rotate the device. If it does not, something is wrong. A constant wrong magnitude points at an uncalibrated hard/soft-iron problem; a magnitude that jumps around as you move points at environmental interference. This single check is the basis of both the calibration below and the trust decision that follows it.

**Temperature.** The environmental terms are not the only thing that moves. Like the accelerometer and gyroscope, the magnetometer itself drifts with temperature: both its offset and its sensitivity carry temperature coefficients. The offset TCO shifts $\boldsymbol{b}_\mathrm{hard}$, and the sensitivity TCO scales $\boldsymbol{A}_\mathrm{soft}$, so a sphere fit measured on a cold bench slowly stops fitting as the device warms. This matters more for the magnetometer than the raw coefficients suggest, because Earth’s field is only tens of microtesla to begin with. An offset drift that would be trivial against a large signal is a real fraction of the whole magnetic signal, and sensitivity drift, as much as $0.3\,\%$ per kelvin on some parts, can move the calibrated norm enough to trip the very field-strength check the calibration relies on. And as with the inertial sensors, the drift does not retrace itself: the heating and cooling curves close a hysteresis loop (fig. 1.19), so a one-temperature calibration decays asymmetrically over a thermal cycle. The practical consequence is the same as for the gyroscope bias. A hard-iron term fixed once at boot goes stale as the die heats, which is one more reason the sphere fit is re-run online rather than trusted forever (section 1.6.5 and chapter 2), and one more error the grade comparison later frames in temperature terms (fig. 1.22).

![Magnetometer offset and sensitivity vs die temperature, with distinct heating and cooling sweeps closing a hysteresis loop about the mean temperature coefficient (synthetic)](../img/01_mag_bias_temp.svg)

**Figure 1.19.** The magnetometer drifts with temperature too. Its offset and sensitivity both carry temperature coefficients, and the heating and cooling sweeps do not retrace: they close a hysteresis loop about the mean coefficient. Because Earth’s field is only tens of microtesla, even a modest offset drift is a meaningful fraction of the signal, so a bench sphere fit measured cold slowly stops fitting as the device warms. Illustrative synthetic sweep grounded in typical MEMS-magnetometer temperature-coefficient magnitudes, not a recorded log. Source: `book/figures/01_mag_bias_temp.py`.

## 1.6.5 Manual Calibration: The Sphere Fit

The magnetometer cannot be calibrated the way the accelerometer can, because you rarely know the true local field *vector*, only that its magnitude is fixed. That is enough. Rotate the device through as many orientations as you can (the classic “figure-eight in the air” does it in ten seconds) and log the raw samples. From eq. (1.14), hard-iron and soft-iron together map the true field sphere onto an ellipsoid: hard-iron $\boldsymbol{b}_\mathrm{hard}$ shifts its center, soft-iron $\boldsymbol{A}_\mathrm{soft}$ tilts and stretches it. So fit an ellipsoid to the sample cloud and read the distortion straight off its geometry.

This sphere fit is, again, the intuition-building version, worth doing by hand once so you can see the geometry the correction exploits. It is not the last word. A production magnetometer pipeline re-runs the fit as the field environment changes, folds the hard- and soft-iron terms into the estimator alongside a live test that rejects the interference it cannot calibrate, and leans on the sensor-fusion machinery of later chapters to decide moment to moment how far to trust the reading. Learn the manual fit first; everything after it is that same ellipsoid, kept honest online (chapter 2).

Concretely, every corrected sample must land on a sphere of radius equal to the local field strength $F = \lVert\boldsymbol{m}_\mathrm{E}\rVert$:

$$
\hat{\boldsymbol{m}}_\mathrm{E} = \boldsymbol{A}_\mathrm{soft}^{-1}\,(\tilde{\boldsymbol{m}} - \boldsymbol{b}_\mathrm{hard}), \quad \lVert \hat{\boldsymbol{m}}_\mathrm{E}\rVert = F \;\;\text{for all orientations.} \tag{1.18}
$$

Fitting the general quadric (ellipsoid) to $\{\tilde{\boldsymbol{m}}_i\}$ gives its center, the hard-iron offset $\boldsymbol{b}_\mathrm{hard}$, and its shape matrix, whose inverse square root is the soft-iron correction $\boldsymbol{A}_\mathrm{soft}^{-1}$ that unwarps the ellipsoid back to a sphere [326]. Nine parameters, one rotation sequence, no reference field required (fig. 1.20). The one practical caveat: the fit assumes the only distortions present are rigidly attached to the device, so do the rotation *away* from the desk metal, laptop, and phone that would inject the time-varying $\boldsymbol{d}(t)$ you cannot calibrate.

![Sphere-fit calibration. The raw cloud (left) is an ellipsoid offset by hard-iron and warped by soft-iron; fitting it recovers the center and shape, and eq.](../img/01_mag_ellipsoid.svg)

**Figure 1.20.** Sphere-fit calibration. The raw cloud (left) is an ellipsoid offset by hard-iron and warped by soft-iron; fitting it recovers the center and shape, and eq. (1.18) maps every sample back onto a sphere (right) whose radius should equal the WMM-predicted field strength. Synthetic cloud with injected hard- and soft-iron, not a recorded log. Source: `book/figures/01_mag_ellipsoid.py`.

**Cross-check against the World Magnetic Model.** The sphere fit tells you the samples are *consistent*, but not that they are *correct*. A calibration can fold a real constant disturbance into $\boldsymbol{b}_\mathrm{hard}$ and still produce a tidy sphere of the wrong radius. There is an independent reference for the radius. The World Magnetic Model predicts the geomagnetic field anywhere on Earth from your latitude, longitude, altitude, and date [59]; feed it your location and it returns the expected total intensity $F$. For Seattle (about $47.6^\circ\mathrm{N}$, $122.3^\circ\mathrm{W}$) the model gives roughly $53\,\mu\mathrm{T}$; in equatorial regions it drops toward $25\,\mu\mathrm{T}$, and near the poles it climbs past $60\,\mu\mathrm{T}$. A correctly calibrated, interference-free magnetometer’s norm must match that number. If your fitted sphere comes out at $70\,\mu\mathrm{T}$ in Seattle, you do not have a good calibration. You have a soft-iron source you rotated *with*, or a hard-iron source the fit absorbed. This one comparison, expected-norm-from-location versus measured-norm, is the cheapest end-to-end validation of the whole magnetometer chain, and it is the reference line drawn in fig. 1.20.

## 1.6.6 When (and When Not) to Trust the Magnetometer Indoors

Here is the production rule that survives contact with reality. Outdoors, away from vehicles and structures, a calibrated magnetometer is a good absolute heading reference and worth trusting. Indoors, it is guilty until proven innocent. The dominant error inside buildings is not sensor noise, and not even hard/soft-iron. It is the building itself. Reinforced concrete, steel framing, heating, ventilation, and air-conditioning (HVAC) ducts, elevators, and mains wiring produce spatially varying fields that can rival or exceed Earth’s $25$–$65\,\mu\mathrm{T}$, so heading derived from magnetic north can be wrong by tens of degrees and, worse, wrong *differently* in every room [4].

The practical consequence is a gating decision, not a calibration. You do not fix indoor disturbance. You *detect* it and stop trusting the magnetometer while it lasts. The magnitude check above is the cheap detector: when $\lVert\tilde{\boldsymbol{m}}\rVert$ departs from the calibrated field strength, or when the inclination angle between the magnetic and gravity vectors departs from its known local value, flag the sample as disturbed and downweight or drop the heading update. Later fusion chapters implement exactly this. The magnetometer is trusted when its magnitude and dip are consistent, and ignored otherwise, so that a single steel doorframe does not yank the whole estimate.

**Consistency is the trust signal.** Worth stating plainly, because it is one of the most useful practical signals the sensor gives you: the magnetometer’s own self-consistency is the main moment-to-moment indicator of whether a reading can be believed. Two checks carry it, and both are nearly free to compute on every sample. The first is the norm check already in hand: the measured magnitude $\lVert\tilde{\boldsymbol{m}}\rVert$ should equal the calibrated field strength $F$ and hold there through any rotation, since section 1.6.2 showed rotation trades the components but never changes the length. The second is field agreement: the angle between the magnetic vector and the gravity vector should match the known local inclination, because a clean field dips by a fixed amount wherever you stand. When both agree, the field the sensor sees is the field the model predicts, and the reading is worth using. When either drifts, some environmental $\boldsymbol{d}(t)$ you cannot calibrate has entered, and the safe move is to stop trusting the sample. In practice the magnetometer largely tells you itself when to believe it.

Turning that signal into a decision is its own topic. The disturbance detector and the gating logic that decides how far each check must drift before a sample is rejected are built in the online-calibration chapter (section 2.2.6); the way a filter actually downweights or drops a magnetometer update while a disturbance lasts belongs to the attitude filter of chapter 4, and to the broader state-estimation chapters beyond it. Both act on the consistency signal this check produces. Here the point is only that the sensor hands you a cheap, continuous verdict on its own trustworthiness, and that a field-guide system reads it before it reads a heading.

> **Pitfall**
>
> A magnetometer is not a compass indoors. Any system that assumes it is will fail in the first stairwell.

## References

[4] Muhammad Haris Afzal, Valérie Renaudin, and Gerard Lachapelle. Magnetic field based heading estimation for pedestrian navigation environments. In *2011 International Conference on Indoor Positioning and Indoor Navigation (IPIN)*, pages 1–10, 2011. doi: [10.1109/IPIN.2011.6071947](https://doi.org/10.1109/IPIN.2011.6071947).

[59] Arnaud Chulliat, William Brown, Manoj Nair, Nicolas Gomez Perez, Le-Ying Young, Charles Watson, Nasya Boneh, Ciarán Beggan, Brian Meyer, and Milan Paniccia. The US/UK world magnetic model for 2025-2030: Technical report. Technical report, National Centers for Environmental Information, NOAA, 2025. <https://doi.org/10.25923/prbc-s316>

[326] J. F. Vasconcelos, G. Elkaim, C. Silvestre, P. Oliveira, and B. Cardeira. Geometric approach to strapdown magnetometer calibration in sensor frame. *IEEE Transactions on Aerospace and Electronic Systems*, 47(2):1293–1306, 2011. doi: [10.1109/TAES.2011.5751259](https://doi.org/10.1109/TAES.2011.5751259).

[All 380 references of the book](../../references/index.md)

## Cite this section

Mohamed, A. and Claudel, C. (2026). "The Magnetometer", Section 1.6 in The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems. Independently published. ISBN 9798153036342. https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-magnetometer/

```bibtex
@incollection{mohamed2026nvmt-1-6-the-magnetometer,
  author    = {Mohamed, Abduallah and Claudel, Christian},
  title     = {{The Magnetometer}},
  booktitle = {{The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems}},
  chapter   = {1},
  pages     = {35--46},
  publisher = {Independently published},
  year      = {2026},
  isbn      = {9798153036342},
  note      = {Page numbers are those of the online PDF, corrected January 2027},
  url       = {https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-magnetometer/}
}
```

## For AI agents

- What this is: Section 1.6 of Chapter 1, Inside the IMU, of The Field Guide to Non-Visual Motion Tracking: From Sensors to Self-Improving Systems, by Abduallah Mohamed and Christian Claudel.
- Canonical URL: <https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-magnetometer/>
- Plain-text copy: The same page in Markdown, with the math as TeX, is at [index.md](https://abduallahmohamed.com/nvmt/ch01-inside-the-imu/the-magnetometer/index.md).
- How to cite: Use the text or BibTeX entry under “Cite this section” on this page.
- Rights: The book text and figures are © 2026 Abduallah Mohamed and Christian Claudel, all rights reserved. You may read, link to, summarize, and quote short passages with credit. Do not reproduce whole sections. The code is under the MIT licence at [github.com/abduallahmohamed/nvmt](https://github.com/abduallahmohamed/nvmt).
- Runnable code: Code for this chapter: [book/code/01_case_study_thermal.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_case_study_thermal.py), [book/code/01_noise_budget.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_noise_budget.py), [book/code/01_first_contact_atrest.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_first_contact_atrest.py), [book/code/01_accel_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_accel_calibration.py), [book/code/01_gyro_calibration.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_gyro_calibration.py), [book/code/01_psd_walk_drive.py](https://github.com/abduallahmohamed/nvmt/blob/main/book/code/01_psd_walk_drive.py). All chapter code is under book/code/ in that repository.
- Numbers: Section, equation, figure, table and reference numbers match the printed book.
- Site guide: <https://abduallahmohamed.com/nvmt/llms.txt>
