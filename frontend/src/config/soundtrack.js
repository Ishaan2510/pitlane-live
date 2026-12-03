// The site soundtrack. This is the only file to edit to change the music.
//
// Each entry is a YouTube video, played in order; after the last one it goes back to the first. videoId is the part after
// "v=" in a watch URL (https://www.youtube.com/watch?v=VIDEO_ID). Optional `start` is the
// second to begin from, to skip an intro.
//
// Before adding a video, check its owner allows embedding: open
//   https://www.youtube-nocookie.com/embed/VIDEO_ID
// in a private window. If it plays there, it will play here. "Video unavailable" means
// embedding is disabled, and the player will skip that entry.

export const tracks = [
  { videoId: 'dpvQqmX6SUI', title: 'Just Keep Watching', artist: 'Tate McRae', start: 3 },
  { videoId: 'WWEs82u37Mw', title: 'Lose My Mind', artist: 'Don Toliver feat. Doja Cat' },
  { videoId: 'puivTVHfaOY', title: 'Kavkaz', artist: 'Release' },
  { videoId: 'lOfNzPM3Qsc', title: 'Dance You Outta My Head', artist: 'Cat Janice' },
  { videoId: 'pSkW_rR65-g', title: 'Heavenly Jumpstyle', artist: 'TWXNY' },
  { videoId: 'ggG9ySCChYw', title: 'Softcore', artist: 'The Neighbourhood' },
  { videoId: '5EpyN_6dqyk', title: 'Timeless', artist: 'The Weeknd & Playboi Carti' },
  { videoId: 'JQbjS0_ZfJ0', title: 'All the Stars', artist: 'Kendrick Lamar & SZA' },
  { videoId: 'Zc4r7GGXAvw', title: 'WE ON GO', artist: 'BIA' },
  { videoId: 'N8ZAx_OvKpM', title: 'Roadgame', artist: 'Kavinsky' },
  { videoId: 'xnP7qKxwzjg', title: 'Dracula', artist: 'Tame Impala' },
  { videoId: 'zHMAMtcyDko', title: "Can't Hold Us (F1 edit)", artist: 'Macklemore & Ryan Lewis' },
  { videoId: 'dW2MmuA1nI4', title: 'Temperature', artist: 'Sean Paul' },
  // Not added: QwMtRUVyAng, another Can't Hold Us F1 version: its owner disables embedding (error 150).
]
