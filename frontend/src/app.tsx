import { useEffect } from "react"
import { Blocks, Palette, ArrowUpRight } from "lucide-react"
import { Link, NavLink, Outlet, useLocation } from "react-router-dom"

import { Button } from "@/components/ui/button"

export function Shell() {
  const { pathname } = useLocation()
  useEffect(() => {
    const heading = document.querySelector("h1")
    document.title = (heading?.textContent || "Workspace") + " · TrustRAG"
    document.getElementById("main")?.focus({ preventScroll: true })
    window.scrollTo(0, 0)
  }, [pathname])
  return (
    <>
      <a href="#main" className="skip">
        Skip to content
      </a>
      <header className="topbar">
        <div className="bar-content">
          <Link className="brand" to="/chat">
            <img width="34" height="34" src="/mark.svg" alt="" />
            TrustRAG
          </Link>
          <nav aria-label="Interface">
            <NavLink to="/appearance" end>
              <Palette aria-hidden />
              Appearance
            </NavLink>
            <NavLink to="/components">
              <Blocks aria-hidden />
              Components
            </NavLink>
          </nav>
          <a
            className="repo"
            href="https://github.com/LalitChaudhari851/TrustRAG"
            target="_blank"
            rel="noopener noreferrer"
          >
            GitHub
            <ArrowUpRight size={16} aria-hidden />
          </a>
        </div>
      </header>
      <main id="main" tabIndex={-1}>
        <Outlet />
      </main>
    </>
  )
}

export function RouteError() {
  return (
    <section className="mx-auto max-w-lg p-8">
      <h1>Unable to open this view</h1>
      <p className="my-5">Reload the interface to try again.</p>
      <Button asChild>
        <a href="/">Open sign-in</a>
      </Button>
    </section>
  )
}
export function Missing() {
  return (
    <section>
      <h1>Page unavailable</h1>
      <Button asChild className="mt-6">
        <Link to="/chat">Back to workspace</Link>
      </Button>
    </section>
  )
}
