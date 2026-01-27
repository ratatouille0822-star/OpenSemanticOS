import { useState } from 'react'
import { apiFetch, setToken } from '../api.js'

function Login({ onLogin }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')
    setLoading(true)
    try {
      const data = await apiFetch('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({ username, password })
      })
      setToken(data.access_token)
      onLogin()
    } catch {
      setError('登录失败，请检查账号与密码')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="page login-page">
      <div className="panel">
        <h1>OpenSemanticOS</h1>
        <p className="subtitle">语义查询操作系统 · 原型环境</p>
        <form onSubmit={handleSubmit}>
          <label>
            用户名
            <input value={username} onChange={(e) => setUsername(e.target.value)} required />
          </label>
          <label>
            密码
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </label>
          {error && <div className="error">{error}</div>}
          <button type="submit" disabled={loading}>
            {loading ? '登录中...' : '登录'}
          </button>
        </form>
      </div>
    </div>
  )
}

export default Login
