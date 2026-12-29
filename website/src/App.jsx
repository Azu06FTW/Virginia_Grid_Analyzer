import { useEffect } from 'react'
import { HashRouter, NavLink, Route, Routes, useLocation } from 'react-router'
import DataHealth from './pages/DataHealth.jsx'
import DemandGrowth from './pages/DemandGrowth.jsx'
import Method from './pages/Method.jsx'
import Overview from './pages/Overview.jsx'

const PAGES = [
  { path: '/', name: 'Overview', page: <Overview /> },
  { path: '/demand-growth', name: 'Demand growth', page: <DemandGrowth /> },
  { path: '/data-health', name: 'Data health', page: <DataHealth /> },
  { path: '/method', name: 'Method', page: <Method /> },
]

/** Each page gets its own title and starts at the top. */
function PageChange() {
  const { pathname } = useLocation()
  useEffect(() => {
    const name = PAGES.find((page) => page.path === pathname)?.name ?? 'Page not found'
    document.title = `${name} | Virginia Grid Intelligence Platform`
    window.scrollTo(0, 0)
  }, [pathname])
  return null
}

export default function App() {
  // Hash addresses (/#/demand-growth), because GitHub Pages only knows the first page
  return (
    <HashRouter>
      <PageChange />
      <header>
        <p className="site-name">Virginia Grid Intelligence Platform</p>
        <nav aria-label="Pages">
          {PAGES.map(({ path, name }) => <NavLink key={path} to={path} end>{name}</NavLink>)}
        </nav>
      </header>
      <main>
        <Routes>
          {PAGES.map(({ path, page }) => <Route key={path} path={path} element={page} />)}
          <Route path="*" element={<h1>Page not found</h1>} />
        </Routes>
      </main>
      <footer>
        <p>
          Sources: <a href="https://www.eia.gov/opendata/">U.S. Energy Information
          Administration</a> for electricity, and <a href="https://open-meteo.com/">Weather data by
          Open-Meteo.com</a> (<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>),
          averaged by day here.
        </p>
        <p>
          Dominion&rsquo;s zone (DOM) covers parts of Virginia and North Carolina, not all of
          Virginia. This is a student portfolio project, not an official or operational tool.
        </p>
      </footer>
    </HashRouter>
  )
}
