export function totalDuration(tracks) {
  return tracks.reduce((total, track) => total + track.seconds, 0);
}
