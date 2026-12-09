// Owner/repo for data/mappings.json. Vite replaces __GITHUB_REPOSITORY__ from
// GITHUB_REPOSITORY (or VITE_GITHUB_REPOSITORY) at dev and build time.
export const GITHUB_REPOSITORY = __GITHUB_REPOSITORY__

// Fresh on every load. The query string bypasses raw.githubusercontent.com's
// ~5 minute CDN cache so a save shows up on the next visit.
export function mappingsRawUrl() {
  return `https://raw.githubusercontent.com/${GITHUB_REPOSITORY}/main/data/mappings.json?t=${Date.now()}`
}
