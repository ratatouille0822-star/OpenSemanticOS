import { useEffect, useState } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { apiFetch, getToken, setToken } from './api.js'
import Layout from './components/Layout.jsx'
import Admin from './pages/Admin.jsx'
import Login from './pages/Login.jsx'
import Project from './pages/Project.jsx'

function AppRoutes() {
  const navigate = useNavigate()
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  const fetchUser = async () => {
    const token = getToken()
    if (!token) {
      setLoading(false)
      return
    }
    try {
      const data = await apiFetch('/api/auth/me')
      setUser(data)
    } catch {
      setToken(null)
      setUser(null)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchUser()
  }, [])

  const handleLogin = async () => {
    await fetchUser()
    navigate('/project')
  }

  const handleLogout = () => {
    setToken(null)
    setUser(null)
    navigate('/login')
  }

  if (loading) {
    return <div className="page">加载中...</div>
  }

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/project" /> : <Login onLogin={handleLogin} />} />
      <Route element={user ? <Layout user={user} onLogout={handleLogout} /> : <Navigate to="/login" />}>
        <Route path="/project" element={<Project />} />
        <Route path="/admin" element={<Admin user={user} />} />
      </Route>
      <Route path="/" element={<Navigate to={user ? '/project' : '/login'} />} />
    </Routes>
  )
}

function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  )
}

export default App
