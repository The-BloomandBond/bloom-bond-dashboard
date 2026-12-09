import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Actions exports GITHUB_REPOSITORY as "owner/repo" on every job. A local shell
// can set that or VITE_GITHUB_REPOSITORY. This fallback is the only owner/repo
// literal; published builds take the value from the environment, so moving the
// repository does not require an edit for the deployed site.
const FALLBACK_REPOSITORY = 'The-BloomandBond/bloom-bond-dashboard'
const repository = process.env.VITE_GITHUB_REPOSITORY
  || process.env.GITHUB_REPOSITORY
  || FALLBACK_REPOSITORY

export default defineConfig({
  plugins: [react()],
  // Project Pages site. The path is the repository name, which is unchanged.
  base: '/bloom-bond-dashboard/',
  define: {
    __GITHUB_REPOSITORY__: JSON.stringify(repository),
  },
})
