// Team colours for the charts and race views, and the hand-written driver profiles shown
// on The Grid. Rosters, numbers and every statistic come from the pipeline's season.json
// and career.json (services/data.js), never from this file.

export const TEAM_COLORS = {
  'Alpine':          '#FF87BC',
  'Aston Martin':    '#229971',
  'Audi':            '#ffffff',
  'Cadillac':        '#CC0000',
  'Ferrari':         '#E8002D',
  'Haas':            '#B6BABD',
  'McLaren':         '#FF8000',
  'Mercedes':        '#27F4D2',
  'Racing Bulls':    '#6692FF',
  'Red Bull Racing': '#3671C6',
  'Williams':        '#64C4FF',
  // 2024/2025 names as FastF1 emits them
  'Haas F1 Team':    '#B6BABD',
  'RB':              '#6692FF',
  'Kick Sauber':     '#52E252',
  'Sauber':          '#52E252',
}

// The one place team names are shortened for display: the data keeps the entry names
// ("Haas F1 Team"), every page shows these. A team missing here shows its own name.
export const TEAM_NAMES = {
  'Haas F1 Team': 'Haas',
  'Kick Sauber':  'Sauber',
}
export const teamName = team => TEAM_NAMES[team] || team

// Hand-written profile per driver code: nationality, date of birth and a short bio.
// A driver missing here has no profile on The Grid.
export const DRIVER_BIOS = {
  GAS: { nationality: 'French', dob: '7 Feb 1996',
         bio: 'Gasly took his maiden F1 victory at Monza 2021 in one of the sport\'s great upsets. A consistent performer who earned his Alpine seat after years at the sharp end of the midfield.' },
  COL: { nationality: 'Argentine', dob: '27 May 2003',
         bio: 'The Argentine rookie announced himself with strong performances after mid-season promotion in 2024. Now with a full season at Alpine, he is one of the most exciting young talents on the grid.' },
  ALO: { nationality: 'Spanish', dob: '29 Jul 1981',
         bio: 'A two-time world champion and widely considered one of the greatest drivers of all time. Still competing at the highest level into his mid-40s, Alonso\'s racecraft and tire management remain peerless.' },
  STR: { nationality: 'Canadian', dob: '29 Oct 1998',
         bio: 'The Canadian has developed steadily over his F1 career. A pole position at Istanbul in 2020 and several podiums demonstrate that on his day, Stroll can mix it at the front.' },
  HUL: { nationality: 'German', dob: '19 Aug 1987',
         bio: 'The man with the most starts without a podium in F1 history — yet Hulkenberg\'s pace and consistency earned him a coveted seat at the rebranded Audi works team for the new era.' },
  BOR: { nationality: 'Brazilian', dob: '14 Oct 2004',
         bio: 'The reigning F2 champion and protégé of Fernando Alonso. Bortoleto arrives in F1 with enormous expectations after dominating the junior categories.' },
  PER: { nationality: 'Mexican', dob: '26 Jan 1990',
         bio: 'Checo\'s 2022 season showed the world what he is capable of. Now at the new Cadillac outfit, the Mexican is tasked with helping build an American team from the ground up.' },
  BOT: { nationality: 'Finnish', dob: '28 Aug 1989',
         bio: 'Ten race victories and over 20 pole positions tell the story of a driver who was consistently brilliant. Bottas brings enormous experience and development ability to the new Cadillac project.' },
  LEC: { nationality: 'Monégasque', dob: '16 Oct 1997',
         bio: 'The fastest qualifier of his generation. Leclerc has been the heartbeat of Ferrari\'s revival, and with Hamilton alongside him, 2026 represents arguably the strongest Ferrari lineup in decades.' },
  HAM: { nationality: 'British', dob: '7 Jan 1985',
         bio: 'The most decorated driver in F1 history. Seven championships, and the records for wins and poles. Hamilton\'s move to Ferrari in 2026 is the most seismic driver transfer in decades.' },
  OCO: { nationality: 'French', dob: '17 Sep 1996',
         bio: 'A race winner at Hungary 2021 who brings race-winning pedigree to Haas. Known for his tenacious defending and ability to extract the maximum from the machinery.' },
  BEA: { nationality: 'British', dob: '8 May 2005',
         bio: 'Made his debut as a teenager standing in for Ferrari at Saudi Arabia 2024 and immediately impressed. Bearman is one of the brightest British talents since Hamilton himself.' },
  NOR: { nationality: 'British', dob: '13 Nov 1999',
         bio: 'The 2024 title challenger who pushed Verstappen all the way to the final race. Norris has developed into a complete driver and is widely tipped as a future champion.' },
  PIA: { nationality: 'Australian', dob: '6 Apr 2001',
         bio: 'The reigning F3 and F2 champion who backed it up in F1 immediately. Piastri\'s cool head under pressure and natural pace make him a generational talent.' },
  RUS: { nationality: 'British', dob: '15 Feb 1998',
         bio: 'The meticulous technician. Russell never wastes a point, extracts everything from the car and is now leading Mercedes\' charge for a return to the top as their new lead driver.' },
  ANT: { nationality: 'Italian', dob: '25 Aug 2006',
         bio: 'The youngest driver on the 2026 grid. Antonelli is Mercedes\' most prized prospect in years — promoted directly to replace Hamilton after a meteoric rise through junior formulae.' },
  LAW: { nationality: 'New Zealander', dob: '11 Feb 2002',
         bio: 'The New Zealander earned his place through sheer speed and composure as a substitute driver. Now with a full season at Racing Bulls, Lawson is ready to prove himself consistently.' },
  LIN: { nationality: 'British', dob: '12 Jun 2007',
         bio: 'The youngest British driver to reach F1. Lindblad\'s rapid ascent through the Red Bull junior programme signals the team\'s belief that he is the real deal.' },
  VER: { nationality: 'Dutch', dob: '30 Sep 1997',
         bio: 'Four consecutive world championships. Verstappen has rewritten the record books and is widely regarded as the dominant force of his generation. Ruthless, fast and relentless.' },
  HAD: { nationality: 'French', dob: '28 Feb 2004',
         bio: 'The 2024 F2 runner-up who earned the coveted second Red Bull seat. Hadjar has the speed — now the question is whether he can handle the pressure of being Verstappen\'s teammate.' },
  SAI: { nationality: 'Spanish', dob: '1 Sep 1994',
         bio: 'A race winner and consistent points scorer who left Ferrari after Hamilton\'s arrival. Sainz brings championship-level experience to Williams as they target a return to the front.' },
  ALB: { nationality: 'Thai', dob: '23 Mar 1996',
         bio: 'The Williams cornerstone. Albon has been instrumental in the team\'s revival and is one of the most well-liked figures in the paddock. Consistent, intelligent and relentlessly positive.' },
}

export function teamColor(team) {
  return TEAM_COLORS[team] || '#888'
}
