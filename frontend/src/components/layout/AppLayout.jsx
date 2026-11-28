import { useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import Sidebar from './Sidebar'
import Header from './Header'
import ChatPanel from './ChatPanel'
import MapView from '../map/MapView'

const routeTitles = {
  '/app': 'dashboard',
  '/app/navigation': 'navigation',
  '/app/weather': 'weather',
  '/app/alerts': 'alerts',
  '/app/saved': 'saved',
  '/app/settings': 'settings',
}

export default function AppLayout() {
  const location = useLocation()
  const [mobileChatOpen, setMobileChatOpen] = useState(false)
  const currentPage = routeTitles[location.pathname] || 'dashboard'

  return (
    <div className="app-layout">
      <Sidebar />
      <main className="workspace">
        <Header
          title={currentPage}
          onOpenChat={() => setMobileChatOpen(true)}
        />
        <section className="page-region" aria-label={`${currentPage} panel`}>
          <Outlet />
        </section>
        <div className="workspace-body">
          <section className="map-region" aria-label="Map workspace">
            <MapView />
          </section>
          <aside className={`chat-region ${mobileChatOpen ? 'mobile-open' : ''}`}>
            <button
              className="chat-mobile-close"
              type="button"
              onClick={() => setMobileChatOpen(false)}
              aria-label="Close chat"
            >
              Close
            </button>
            <ChatPanel onQuerySubmitted={() => setMobileChatOpen(false)} />
          </aside>
        </div>
      </main>
    </div>
  )
}
