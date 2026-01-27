import { useEffect, useState } from 'react'
import { apiFetch } from '../api.js'

function Admin({ user }) {
  const [health, setHealth] = useState(null)
  const [users, setUsers] = useState([])
  const [llmConfig, setLlmConfig] = useState({
    provider: 'tongyi',
    base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
    model_name: 'qwen-plus',
    api_key: ''
  })
  const [testReply, setTestReply] = useState('')
  const [chatInput, setChatInput] = useState('')
  const [chatLoading, setChatLoading] = useState(false)
  const [chatError, setChatError] = useState('')
  const [chatMessages, setChatMessages] = useState([])
  const [newUser, setNewUser] = useState({ username: '', password: '', role: 'user' })
  const [sensitiveWords, setSensitiveWords] = useState([])
  const [newWord, setNewWord] = useState('')
  const [skills, setSkills] = useState([])
  const [newSkill, setNewSkill] = useState({ name: '', description: '', content: '' })

  const loadAdminData = async () => {
    const [healthData, userList, words, skillList] = await Promise.all([
      apiFetch('/api/admin/health'),
      apiFetch('/api/admin/users'),
      apiFetch('/api/admin/sensitive-words'),
      apiFetch('/api/admin/skills')
    ])
    setHealth(healthData)
    setUsers(userList)
    setSensitiveWords(words)
    setSkills(skillList)
    try {
      const config = await apiFetch('/api/admin/llm-config')
      setLlmConfig((prev) => ({ ...prev, ...config, api_key: '' }))
    } catch {
      setLlmConfig((prev) => ({ ...prev }))
    }
  }

  useEffect(() => {
    if (user?.role === 'admin') {
      loadAdminData()
    }
  }, [user])

  const handleSaveConfig = async () => {
    await apiFetch('/api/admin/llm-config', {
      method: 'POST',
      body: JSON.stringify(llmConfig)
    })
    await loadAdminData()
  }

  const handleTest = async () => {
    const data = await apiFetch('/api/admin/llm-test', { method: 'POST' })
    setTestReply(data.reply)
  }

  const handleChat = async () => {
    if (!chatInput.trim()) return
    const message = chatInput.trim()
    setChatMessages((prev) => [...prev, { role: 'user', content: message }])
    setChatInput('')
    setChatLoading(true)
    setChatError('')
    try {
      const data = await apiFetch('/api/admin/llm-test', {
        method: 'POST',
        body: JSON.stringify({ message })
      })
      setChatMessages((prev) => [...prev, { role: 'assistant', content: data.reply }])
    } catch (error) {
      const messageText = error?.message || '请求失败'
      setChatError(messageText)
      setChatMessages((prev) => [...prev, { role: 'system', content: messageText }])
    } finally {
      setChatLoading(false)
    }
  }

  const handleCreateUser = async () => {
    if (!newUser.username || !newUser.password) return
    await apiFetch('/api/auth/users', {
      method: 'POST',
      body: JSON.stringify(newUser)
    })
    setNewUser({ username: '', password: '', role: 'user' })
    await loadAdminData()
  }

  const handleAddWord = async () => {
    if (!newWord) return
    await apiFetch('/api/admin/sensitive-words', {
      method: 'POST',
      body: JSON.stringify({ word: newWord })
    })
    setNewWord('')
    await loadAdminData()
  }

  const handleAddSkill = async () => {
    if (!newSkill.name) return
    await apiFetch('/api/admin/skills', {
      method: 'POST',
      body: JSON.stringify(newSkill)
    })
    setNewSkill({ name: '', description: '', content: '' })
    await loadAdminData()
  }

  if (!user || user.role !== 'admin') {
    return (
      <div className="page">
        <h1>管理后台</h1>
        <p>当前账号无权限访问管理后台。</p>
      </div>
    )
  }

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <h1>管理后台</h1>
          <p>用户、LLM 与服务状态管理。</p>
        </div>
      </header>

      <section className="section grid-2">
        <div className="card">
          <h2>服务状态</h2>
          <pre>{health ? JSON.stringify(health, null, 2) : '加载中...'}</pre>
        </div>
        <div className="card">
          <h2>LLM 配置</h2>
          <div className="stack">
            <input
              placeholder="Provider"
              value={llmConfig.provider}
              onChange={(event) => setLlmConfig({ ...llmConfig, provider: event.target.value })}
            />
            <input
              placeholder="Base URL"
              value={llmConfig.base_url}
              onChange={(event) => setLlmConfig({ ...llmConfig, base_url: event.target.value })}
            />
            <input
              placeholder="Model"
              value={llmConfig.model_name}
              onChange={(event) => setLlmConfig({ ...llmConfig, model_name: event.target.value })}
            />
            <input
              placeholder="API Key"
              type="password"
              value={llmConfig.api_key}
              onChange={(event) => setLlmConfig({ ...llmConfig, api_key: event.target.value })}
            />
            <button type="button" onClick={handleSaveConfig}>
              保存配置
            </button>
            <button type="button" onClick={handleTest}>
              测试连通性
            </button>
            {testReply && <p className="note">回复：{testReply}</p>}
          </div>
          <div className="stack">
            <textarea
              placeholder="输入一句话，发送给大模型"
              value={chatInput}
              onChange={(event) => setChatInput(event.target.value)}
            />
            <button type="button" onClick={handleChat} disabled={chatLoading}>
              {chatLoading ? '发送中...' : '发送'}
            </button>
            {chatError && <div className="error">{chatError}</div>}
          </div>
          <div className="chat-panel">
            <div className="chat-messages">
              {chatMessages.length ? (
                chatMessages.map((item, index) => (
                  <div key={`${item.role}-${index}`} className={`chat-row ${item.role}`}>
                    <div className="chat-bubble">{item.content}</div>
                  </div>
                ))
              ) : (
                <div className="chat-empty">等待对话内容...</div>
              )}
            </div>
          </div>
        </div>
      </section>

      <section className="section">
        <h2>用户列表</h2>
        <div className="card inline-form">
          <input
            placeholder="用户名"
            value={newUser.username}
            onChange={(event) => setNewUser({ ...newUser, username: event.target.value })}
          />
          <input
            placeholder="密码"
            type="password"
            value={newUser.password}
            onChange={(event) => setNewUser({ ...newUser, password: event.target.value })}
          />
          <select
            value={newUser.role}
            onChange={(event) => setNewUser({ ...newUser, role: event.target.value })}
          >
            <option value="user">普通用户</option>
            <option value="admin">管理员</option>
          </select>
          <button type="button" onClick={handleCreateUser}>
            创建用户
          </button>
        </div>
        <div className="mapping-list">
          {users.map((item) => (
            <div key={item.id} className="mapping-card">
              <strong>{item.username}</strong>
              <span>{item.role}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="section grid-2">
        <div className="card">
          <h2>敏感词</h2>
          <div className="row">
            <input
              placeholder="新增敏感词"
              value={newWord}
              onChange={(event) => setNewWord(event.target.value)}
            />
            <button type="button" onClick={handleAddWord}>
              添加
            </button>
          </div>
          <ul>
            {sensitiveWords.map((item) => (
              <li key={item.id}>{item.word}</li>
            ))}
          </ul>
        </div>
        <div className="card">
          <h2>Skill 配置</h2>
          <div className="stack">
            <input
              placeholder="名称"
              value={newSkill.name}
              onChange={(event) => setNewSkill({ ...newSkill, name: event.target.value })}
            />
            <input
              placeholder="描述"
              value={newSkill.description}
              onChange={(event) => setNewSkill({ ...newSkill, description: event.target.value })}
            />
            <textarea
              placeholder="内容"
              value={newSkill.content}
              onChange={(event) => setNewSkill({ ...newSkill, content: event.target.value })}
            />
            <button type="button" onClick={handleAddSkill}>
              创建 Skill
            </button>
          </div>
          <ul>
            {skills.map((item) => (
              <li key={item.id}>{item.name}</li>
            ))}
          </ul>
        </div>
      </section>
    </div>
  )
}

export default Admin
