export const stageDate = (date: string) =>
  new Intl.DateTimeFormat('en-CA', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  }).format(new Date(`${date}T12:00:00`))

export const venueName = (venue: string) => venue.replace(/\s*\([^)]*\)\s*$/, '').trim()

/** "Drake 2025" is how one tour year was told apart from another; the date already says it. */
export const artistName = (artist: string) => artist.replace(/\s+20\d{2}$/, '')
