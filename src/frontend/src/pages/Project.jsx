import { useEffect, useState } from 'react'
import { apiFetch } from '../api.js'
import TboxGraph from '../components/TboxGraph.jsx'

function Project() {
  const [projects, setProjects] = useState([])
  const [projectName, setProjectName] = useState('')
  const [projectMode, setProjectMode] = useState('long')
  const [activeProject, setActiveProject] = useState(null)

  const [ontologies, setOntologies] = useState([])
  const [dataSources, setDataSources] = useState([])
  const [mappings, setMappings] = useState([])
  const [ontologyClasses, setOntologyClasses] = useState([])
  const [tboxGraph, setTboxGraph] = useState(null)
  const [tboxLoading, setTboxLoading] = useState(false)
  const [tboxError, setTboxError] = useState('')
  const [selectedOntologyId, setSelectedOntologyId] = useState(null)
  const [selectedDatasourceIds, setSelectedDatasourceIds] = useState(new Set())
  const [selectedMappingIds, setSelectedMappingIds] = useState(new Set())

  const [ontologyFile, setOntologyFile] = useState(null)

  const [dsName, setDsName] = useState('')
  const [dsType, setDsType] = useState('file')
  const [dsFiles, setDsFiles] = useState([])
  const [jdbcUrl, setJdbcUrl] = useState('')
  const [jdbcUser, setJdbcUser] = useState('')
  const [jdbcPassword, setJdbcPassword] = useState('')
  const [jdbcTable, setJdbcTable] = useState('')

  const [nlQuery, setNlQuery] = useState('')
  const [dslResult, setDslResult] = useState(null)
  const [guardResult, setGuardResult] = useState(null)
  const [sparqlResult, setSparqlResult] = useState('')
  const [queryResult, setQueryResult] = useState(null)
  const [materialResults, setMaterialResults] = useState({})
  const [matchStatus, setMatchStatus] = useState({ state: 'idle', message: '' })

  const datasourceNames = new Map(dataSources.map((item) => [item.id, item.name]))

  const flattenMappings = (mappingJson) => {
    if (!mappingJson) return []
    if (Array.isArray(mappingJson.mappings) && mappingJson.mappings.length) {
      return mappingJson.mappings
    }
    if (Array.isArray(mappingJson.classes)) {
      const flat = []
      mappingJson.classes.forEach((cls) => {
        cls.properties?.forEach((prop) => {
          prop.matches?.forEach((match) => {
            const column = typeof match === 'string' ? match : match.column
            flat.push({
              class: cls.class,
              property: prop.name,
              column,
              score: typeof match === 'object' ? match.score : null,
              reason: typeof match === 'object' ? match.reason : ''
            })
          })
        })
      })
      return flat
    }
    return []
  }

  const buildMatchLookup = (mappingJson) => {
    const lookup = new Map()
    flattenMappings(mappingJson).forEach((item) => {
      if (!item.class || !item.property || !item.column) return
      if (!lookup.has(item.class)) {
        lookup.set(item.class, new Map())
      }
      const propMap = lookup.get(item.class)
      if (!propMap.has(item.property)) {
        propMap.set(item.property, [])
      }
      propMap.get(item.property).push(item)
    })
    return lookup
  }

  const mappingSummary = (mappingJson) => {
    const matches = flattenMappings(mappingJson)
    const unmatchedProps = mappingJson?.unmatched_properties || []
    const unmatchedCols = mappingJson?.unmatched_columns || []
    return {
      matchCount: matches.length,
      unmatchedPropsCount: unmatchedProps.length,
      unmatchedColsCount: unmatchedCols.length
    }
  }

  const loadProjects = async () => {
    const data = await apiFetch('/api/projects')
    setProjects(data)
    if (!activeProject && data.length) {
      setActiveProject(data[0])
    }
  }

  const loadProjectData = async (projectId) => {
    const [onto, ds, map] = await Promise.all([
      apiFetch(`/api/ontology?project_id=${projectId}`),
      apiFetch(`/api/datasource?project_id=${projectId}`),
      apiFetch(`/api/mapping?project_id=${projectId}`)
    ])
    setOntologies(onto)
    setDataSources(ds)
    setMappings(map)
    setSelectedDatasourceIds((prev) => {
      const valid = new Set()
      ds.forEach((item) => {
        if (prev.has(item.id)) {
          valid.add(item.id)
        }
      })
      return valid
    })
    setSelectedMappingIds((prev) => {
      const valid = new Set()
      map.forEach((item) => {
        if (prev.has(item.id)) {
          valid.add(item.id)
        }
      })
      return valid
    })
    if (onto.length && !selectedOntologyId) {
      setSelectedOntologyId(onto[0].id)
    }
  }

  useEffect(() => {
    loadProjects()
  }, [])

  useEffect(() => {
    if (activeProject) {
      setSelectedOntologyId(null)
      setSelectedDatasourceIds(new Set())
      setSelectedMappingIds(new Set())
      setMaterialResults({})
      setMatchStatus({ state: 'idle', message: '' })
      loadProjectData(activeProject.id)
    }
  }, [activeProject])

  useEffect(() => {
    const fetchClasses = async () => {
      if (!selectedOntologyId) {
        setOntologyClasses([])
        setTboxGraph(null)
        setTboxError('')
        return
      }
      const data = await apiFetch(`/api/ontology/classes?ontology_id=${selectedOntologyId}`)
      setOntologyClasses(data)
    }
    fetchClasses()
  }, [selectedOntologyId])

  const fetchTboxGraph = async () => {
    if (!selectedOntologyId) return
    setTboxLoading(true)
    setTboxError('')
    try {
      const data = await apiFetch(`/api/ontology/graph?ontology_id=${selectedOntologyId}`)
      setTboxGraph(data)
    } catch (err) {
      setTboxError('TBox 可视化数据加载失败')
    } finally {
      setTboxLoading(false)
    }
  }

  useEffect(() => {
    if (selectedOntologyId) {
      fetchTboxGraph()
    }
  }, [selectedOntologyId])

  const handleCreateProject = async () => {
    if (!projectName) return
    const data = await apiFetch('/api/projects', {
      method: 'POST',
      body: JSON.stringify({ name: projectName, mode: projectMode })
    })
    setProjectName('')
    setProjects((prev) => [data, ...prev])
    setActiveProject(data)
  }

  const handleUploadOntology = async () => {
    if (!ontologyFile || !activeProject) return
    const formData = new FormData()
    formData.append('project_id', activeProject.id)
    formData.append('file', ontologyFile)
    await apiFetch('/api/ontology/upload', {
      method: 'POST',
      body: formData
    })
    setOntologyFile(null)
    await loadProjectData(activeProject.id)
  }

  const handleUploadDatasource = async () => {
    if (!activeProject) return
    if (dsType === 'file') {
      if (!dsFiles.length) return
      await Promise.all(
        dsFiles.map((file) => {
          const formData = new FormData()
          formData.append('project_id', activeProject.id)
          formData.append('name', file.name)
          formData.append('type', 'file')
          formData.append('file', file)
          return apiFetch('/api/datasource/upload', {
            method: 'POST',
            body: formData
          })
        })
      )
      setDsFiles([])
      setDsName('')
    } else {
      if (!dsName || !jdbcUrl || !jdbcUser) return
      const formData = new FormData()
      formData.append('project_id', activeProject.id)
      formData.append('name', dsName)
      formData.append('type', 'jdbc')
      formData.append('jdbc_url', jdbcUrl)
      formData.append('jdbc_user', jdbcUser)
      formData.append('jdbc_password', jdbcPassword)
      formData.append('table_name', jdbcTable)
      await apiFetch('/api/datasource/upload', {
        method: 'POST',
        body: formData
      })
      setDsName('')
    }
    setJdbcUrl('')
    setJdbcUser('')
    setJdbcPassword('')
    setJdbcTable('')
    await loadProjectData(activeProject.id)
  }

  const handleAutoMatch = async () => {
    if (!activeProject || !selectedOntologyId || !selectedDatasourceIds.size) return
    setMatchStatus({ state: 'loading', message: '匹配中...' })
    const ids = Array.from(selectedDatasourceIds)
    try {
      await apiFetch(
        `/api/mapping/auto-match?project_id=${activeProject.id}&ontology_id=${selectedOntologyId}&datasource_ids=${ids.join(',')}`,
        { method: 'POST' }
      )
      await loadProjectData(activeProject.id)
      setMatchStatus({ state: 'success', message: '匹配完成' })
    } catch (error) {
      const message = error?.message || '匹配失败'
      setMatchStatus({ state: 'error', message })
    }
  }

  const handleMaterialize = async () => {
    if (!activeProject || !selectedMappingIds.size) return
    const results = {}
    await Promise.all(
      Array.from(selectedMappingIds).map(async (mappingId) => {
        const result = await apiFetch(
          `/api/materialize?project_id=${activeProject.id}&mapping_id=${mappingId}`,
          { method: 'POST' }
        )
        results[mappingId] = result
      })
    )
    setMaterialResults(results)
  }

  const handleQuery = async () => {
    if (!activeProject || !nlQuery) return
    const dsl = await apiFetch('/api/query/nl-to-dsl', {
      method: 'POST',
      body: JSON.stringify({ project_id: activeProject.id, nl: nlQuery })
    })
    setDslResult(dsl)

    const guard = await apiFetch(`/api/query/guard?project_id=${activeProject.id}`, {
      method: 'POST',
      body: JSON.stringify(dsl)
    })
    setGuardResult(guard)
    if (!guard.pass) return

    const compile = await apiFetch('/api/query/compile', {
      method: 'POST',
      body: JSON.stringify(dsl)
    })
    setSparqlResult(compile.sparql)

    const execResult = await apiFetch(`/api/query/execute?project_id=${activeProject.id}`, {
      method: 'POST',
      body: JSON.stringify(compile)
    })
    setQueryResult(execResult)
  }

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <h1>工程工作台</h1>
          <p>管理本体、数据源、匹配与查询链路。</p>
        </div>
        <div className="project-select">
          <span>当前工程</span>
          <select
            value={activeProject?.id || ''}
            onChange={(event) => {
              const selected = projects.find((item) => item.id === Number(event.target.value))
              setActiveProject(selected)
            }}
          >
            <option value="" disabled>
              请选择
            </option>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.name} ({project.mode})
              </option>
            ))}
          </select>
        </div>
      </header>

      <section className="section">
        <h2>新建工程</h2>
        <div className="row">
          <input
            placeholder="工程名称"
            value={projectName}
            onChange={(event) => setProjectName(event.target.value)}
          />
          <select value={projectMode} onChange={(event) => setProjectMode(event.target.value)}>
            <option value="long">长模式</option>
            <option value="short">短模式</option>
          </select>
          <button type="button" onClick={handleCreateProject}>
            创建
          </button>
        </div>
      </section>

      <section className="section grid-2">
        <div className="card">
          <h2>本体上传</h2>
          <input type="file" onChange={(event) => setOntologyFile(event.target.files[0])} />
          <button type="button" onClick={handleUploadOntology}>
            上传本体
          </button>
          <select
            value={selectedOntologyId || ''}
            onChange={(event) => setSelectedOntologyId(Number(event.target.value))}
          >
            <option value="" disabled>
              选择本体
            </option>
            {ontologies.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
          <ul>
            {ontologies.map((item) => (
              <li key={item.id}>{item.name}</li>
            ))}
          </ul>
        </div>
        <div className="card">
          <h2>数据源</h2>
          <div className="stack">
            <select value={dsType} onChange={(event) => setDsType(event.target.value)}>
              <option value="file">文件</option>
              <option value="jdbc">JDBC</option>
            </select>
            {dsType === 'file' ? (
              <input type="file" multiple onChange={(event) => setDsFiles(Array.from(event.target.files || []))} />
            ) : (
              <>
                <input
                  placeholder="数据源名称"
                  value={dsName}
                  onChange={(event) => setDsName(event.target.value)}
                />
                <input
                  placeholder="JDBC URL"
                  value={jdbcUrl}
                  onChange={(event) => setJdbcUrl(event.target.value)}
                />
                <input
                  placeholder="JDBC 用户"
                  value={jdbcUser}
                  onChange={(event) => setJdbcUser(event.target.value)}
                />
                <input
                  placeholder="JDBC 密码"
                  type="password"
                  value={jdbcPassword}
                  onChange={(event) => setJdbcPassword(event.target.value)}
                />
                <input
                  placeholder="表名"
                  value={jdbcTable}
                  onChange={(event) => setJdbcTable(event.target.value)}
                />
              </>
            )}
            <button type="button" onClick={handleUploadDatasource}>
              添加数据源
            </button>
          </div>
          <ul>
            {dataSources.map((item) => (
              <li key={item.id}>
                <label>
                  <input
                    type="checkbox"
                    checked={selectedDatasourceIds.has(item.id)}
                    onChange={(event) => {
                      const next = new Set(selectedDatasourceIds)
                      if (event.target.checked) {
                        next.add(item.id)
                      } else {
                        next.delete(item.id)
                      }
                      setSelectedDatasourceIds(next)
                    }}
                  />
                  {item.name} ({item.type})
                </label>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="section">
        <h2>本体类与数据属性</h2>
        <div className="mapping-list">
          {ontologyClasses.map((item, index) => (
            <div key={`${item.class_name}-${index}`} className="mapping-card">
              <strong>{item.class_name}</strong>
              <div className="pill-group">
                {item.data_properties.map((prop) => (
                  <span key={prop} className="pill-lite">
                    {prop}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="section">
        <TboxGraph graphData={tboxGraph} loading={tboxLoading} onRefresh={fetchTboxGraph} />
        {tboxError && <p className="error">{tboxError}</p>}
      </section>

      <section className="section">
        <h2>匹配结果</h2>
        <button type="button" onClick={handleAutoMatch} disabled={matchStatus.state === 'loading'}>
          {matchStatus.state === 'loading' ? '匹配中...' : '运行自动匹配'}
        </button>
        <button type="button" onClick={handleMaterialize}>
          物化选中 RDF
        </button>
        {matchStatus.state !== 'idle' && (
          <p className={matchStatus.state === 'error' ? 'error' : 'note'}>{matchStatus.message}</p>
        )}
        {selectedMappingIds.size > 0 && <p className="note">已选 {selectedMappingIds.size} 个 Mapping</p>}
        <div className="mapping-list">
          {mappings.map((item) => {
            const mappingJson = item.mapping_json || {}
            const summary = mappingSummary(mappingJson)
            const matchesByClass = buildMatchLookup(mappingJson)
            const displayClasses = Array.isArray(mappingJson.classes)
              ? mappingJson.classes.map((cls) => ({
                  class_name: cls.class,
                  data_properties: (cls.properties || []).map((prop) => prop.name)
                }))
              : ontologyClasses
            const datasourceName = datasourceNames.get(item.datasource_id) || `数据源#${item.datasource_id}`
            return (
              <div key={item.id} className="mapping-card">
                <div className="mapping-header">
                  <label className="mapping-title">
                    <input
                      type="checkbox"
                      checked={selectedMappingIds.has(item.id)}
                      onChange={(event) => {
                        const next = new Set(selectedMappingIds)
                        if (event.target.checked) {
                          next.add(item.id)
                        } else {
                          next.delete(item.id)
                        }
                        setSelectedMappingIds(next)
                      }}
                    />
                    Mapping #{item.id}
                  </label>
                  <span className="mapping-meta">{datasourceName}</span>
                </div>
                <div className="mapping-stats">
                  <span>匹配 {summary.matchCount}</span>
                  <span>未匹配属性 {summary.unmatchedPropsCount}</span>
                  <span>未匹配字段 {summary.unmatchedColsCount}</span>
                </div>
                <div className="mapping-classes">
                  {displayClasses.length ? (
                    displayClasses.map((cls) => {
                      const propMap = matchesByClass.get(cls.class_name) || new Map()
                      return (
                        <div key={cls.class_name} className="mapping-class">
                          <div className="mapping-class-title">{cls.class_name}</div>
                          <div className="mapping-props">
                            {cls.data_properties.map((prop) => {
                              const matches = propMap.get(prop) || []
                              return (
                                <div key={`${cls.class_name}-${prop}`} className="mapping-prop">
                                  <span className="prop-name">{prop}</span>
                                  <div className="prop-matches">
                                    {matches.length ? (
                                      matches.map((match, index) => (
                                        <span
                                          key={`${prop}-${index}`}
                                          className="pill-match"
                                          title={match.reason || ''}
                                        >
                                          {match.column}
                                        </span>
                                      ))
                                    ) : (
                                      <span className="pill-empty">未匹配</span>
                                    )}
                                  </div>
                                </div>
                              )
                            })}
                          </div>
                        </div>
                      )
                    })
                  ) : (
                    <p className="note">当前数据源未匹配到类。</p>
                  )}
                </div>
                <details className="mapping-json">
                  <summary className="json-tag">JSON</summary>
                  <pre>{JSON.stringify(mappingJson, null, 2)}</pre>
                </details>
                {materialResults[item.id] && (
                  <pre>{JSON.stringify(materialResults[item.id], null, 2)}</pre>
                )}
              </div>
            )
          })}
        </div>
      </section>

      <section className="section">
        <h2>对话查询</h2>
        <textarea
          placeholder="请输入问题，例如：有哪些压力值大于 7 的设备？"
          value={nlQuery}
          onChange={(event) => setNlQuery(event.target.value)}
        />
        <button type="button" onClick={handleQuery}>
          运行查询
        </button>
        <div className="query-grid">
          <div>
            <h3>DSL</h3>
            <pre>{dslResult ? JSON.stringify(dslResult, null, 2) : '暂无'}</pre>
          </div>
          <div>
            <h3>Guard</h3>
            <pre>{guardResult ? JSON.stringify(guardResult, null, 2) : '暂无'}</pre>
          </div>
          <div>
            <h3>SPARQL</h3>
            <pre>{sparqlResult || '暂无'}</pre>
          </div>
          <div>
            <h3>执行结果</h3>
            <pre>{queryResult ? JSON.stringify(queryResult, null, 2) : '暂无'}</pre>
          </div>
        </div>
      </section>
    </div>
  )
}

export default Project
