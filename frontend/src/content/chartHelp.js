// The "i" help panel of every Debrief and Strategy chart, in plain language for a new F1
// fan. Edit the wording here. How each chart is computed lives on the model and data
// page (content/strategy-model.md, "How the charts are made"), which every panel links to.
// Keep each panel 60 to 90 words, and explain a term (stint, undercut, degradation,
// Safety Car, VSC) the first time it appears in that panel.

export const HELP = {
  strategy: {
    shows: "Each driver's race as stints, the runs of laps between pit stops, coloured by tyre.",
    read: 'Laps run left to right, drivers in finishing order. A gap between blocks is a pit stop. Shaded columns are Safety Car laps (a car slows the field after an incident) and VSC laps (Virtual Safety Car: a set slow pace).',
    look: [
      'A driver with a much longer first stint than the cars around them was trying to stop one time fewer.',
      'Stops in a shaded column were cheap: the field was slow.',
    ],
  },
  position: {
    shows: "Each driver's position after every lap.",
    read: 'Laps run left to right, first place at the top. Teammates share a colour, the lower finisher dashed. A line ending early is a retirement. Shaded columns are Safety Car laps (a car slows the field after an incident) and VSC laps (Virtual Safety Car: a set slow pace).',
    look: [
      'A sharp drop that recovers a few laps later is a pit stop, not a mistake.',
      'Lines crossing just after a stop often show an undercut: pitting first to pass on fresh tyres.',
    ],
  },
  gap: {
    shows: 'How far each driver was behind the leader, or a driver you pick, after every lap.',
    read: 'Laps run left to right; the reference is the flat line at the top, and lower is further behind. Shaded columns are Safety Car laps (a car slows the field after an incident) and VSC laps (Virtual Safety Car: a set slow pace).',
    look: [
      'Lines closing up together mean a Safety Car.',
      'A line falling about twenty seconds in one lap is a pit stop.',
    ],
  },
  pace: {
    shows: "Each driver's speed on normal racing laps. Pit laps, lap one and laps behind the Safety Car (a car that slows the field after an incident) are left out.",
    read: 'Fastest driver at the top. The box covers their middle half of laps, the line inside is their typical lap, and the whiskers reach the quicker and slower ones. The number on the right is the gap to the fastest.',
    look: [
      'A narrow box means a consistent driver.',
      'Finishing behind a slower box usually means strategy or traffic, not speed.',
    ],
  },
  pits: {
    shows: 'Every pit stop: its cost and its effect on position.',
    read: 'Each row is one stop. Time lost compares the laps into and out of the pits with two normal laps. Against median compares it with a typical stop here: positive is slower. Positions are just before and after the stop.',
    look: [
      'Stops under the Safety Car (a car slows the field after an incident) cost far less.',
      'Places gained through a stop often mean an undercut: pitting first and passing on fresh tyres.',
    ],
  },
  degradation: {
    shows: 'How much slower each tyre got as it aged in this race. That slowing is called degradation.',
    read: "Tyre age in laps runs left to right; higher is slower. Each dot is a lap with the driver's own speed and the fuel burned taken out. The key gives each tyre's seconds lost per lap of age and how sure that figure is.",
    look: [
      'Steeper lines need shorter stints, the runs between stops.',
      'Softs barely steeper than hards make a one-stop race likely.',
      'A low-confidence tyre was run too little to judge.',
    ],
  },
  simGap: {
    shows: 'Lap by lap, the time the driver gains or loses on your strategy compared with their real race.',
    read: "Laps run left to right; below zero is ahead of the real race. The red line is the model's best guess and the band holds 80% of its simulated races. Solid ticks are your stops, dashed the real ones.",
    look: [
      'A dip after an earlier stop that holds is an undercut working: pitting first to use fresh tyres.',
      'A wide band means an uncertain answer.',
    ],
  },
  simPosition: {
    shows: 'Where the driver would have run, lap by lap, on your strategy, against where they really ran.',
    read: 'Laps run left to right, first place at the top. Dashed is the real race, red your strategy. Grey lines are the field exactly as it raced: nobody reacts to your changes.',
    look: [
      'Red above dashed means your call is ahead.',
      'Places gained just before a Safety Car (a car that slows the field after an incident) are fragile: the field bunches up behind it.',
    ],
  },
  simLaps: {
    shows: "The driver's lap times on your strategy and in the real race, coloured by the tyre on the car.",
    read: 'Laps run left to right; higher is slower. Dashed is the real race, solid your strategy; where they overlap the tyres match. Pit laps and Safety Car laps (a car slows the field after an incident) run off the top.',
    look: [
      'A line creeping up through a stint, the run between stops, is degradation: tyres slowing as they age.',
      'A step down after a stop is the gain from fresh tyres.',
    ],
  },
  verdict: {
    shows: 'Where the driver would have finished on your strategy, and how much time it gains or loses.',
    read: 'The headline is the likeliest finish. Bars show how often each position came up in the simulations; the real one is marked. Race time is the change against the real race, with its 80% range. The tag says how far to trust it.',
    look: [
      'Bars spread over many places mean the call is a gamble.',
      'A muted verdict usually involves a Safety Car, which bunches the field, or a tyre the race barely used.',
    ],
  },
  // Standings and The Grid. `source: null` drops the link to the strategy model page,
  // which does not cover them; their counting rules are written out here instead.
  points: {
    shows: 'Championship points after every round for the top six drivers.',
    read: 'Rounds run left to right, points up the side. Teammates share a colour: the lower-placed one is dashed. Sprint points are added in the round they were scored, so a sprint weekend can be a big step.',
    look: [
      'A line that goes flat is a run without points: a retirement or a bad weekend.',
      'Where two lines cross, the order in the championship changed.',
    ],
    source: null,
  },
  matchup: {
    shows: 'How two teammates compare in the same car, counted only over the rounds where both raced for this team.',
    read: 'Each bar splits between the two drivers. Points: race and sprint points in those rounds. Qualifying: who was faster, counted only when both set a time, in the last part of qualifying (Q1, Q2 or Q3) both reached. Race: who finished ahead, counted only when both cars were classified as finishers. The gap is the average difference in that qualifying comparison.',
    look: [
      'Lots more points with a close qualifying score usually means luck or reliability, not speed.',
      'One wet or red-flagged session can move the average gap a long way.',
    ],
    source: null,
  },
}
