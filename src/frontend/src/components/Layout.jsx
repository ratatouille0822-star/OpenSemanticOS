import { Link, Outlet } from 'react-router-dom'

function Layout({ user, onLogout }) {
  return (
    <div className="app-shell">
      <nav className="nav">
        <div className="brand">
          <span className="dot" />
          OpenSemanticOS
        </div>
        <div className="nav-links">
          <Link to="/project">工程</Link>
          <Link to="/admin">管理后台</Link>
        </div>
        <div className="nav-user">
          <span>{user?.username}</span>
          <button type="button" onClick={onLogout}>
            退出
          </button>
        </div>
      </nav>
      <main className="content">
        <Outlet />
      </main>
    </div>
  )
}

export default Layout
