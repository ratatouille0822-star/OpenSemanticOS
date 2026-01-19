const features = [
  {
    title: '本体与数据源上传',
    desc: '支持上传 OWL/RDF/TTL 与 CSV/XLSX/JDBC 配置。'
  },
  {
    title: '自动匹配与映射',
    desc: '分群 + 群内匹配策略，输出 Mapping 配置。'
  },
  {
    title: '受控语义查询',
    desc: 'NL -> DSL -> Guard -> SPARQL -> Ontop。'
  }
]

function App() {
  return (
    <div className="app">
      <header className="hero">
        <div>
          <p className="eyebrow">OpenSemanticOS</p>
          <h1>语义查询操作系统原型</h1>
          <p className="subtitle">
            以 Query Ontology 作为最小语义接口，借助 Semantic Guard
            实现可控、可审计的自然语言查询。
          </p>
        </div>
        <div className="status">
          <p>服务状态</p>
          <div className="pill">Gateway: ok</div>
          <div className="pill">Ontop: unknown</div>
          <div className="pill">LLM: unknown</div>
        </div>
      </header>

      <section className="grid">
        {features.map((item) => (
          <div className="card" key={item.title}>
            <h3>{item.title}</h3>
            <p>{item.desc}</p>
            <button type="button">进入</button>
          </div>
        ))}
      </section>

      <section className="workflow">
        <h2>查询链路</h2>
        <div className="flow">
          <span>NL</span>
          <span>DSL</span>
          <span>Guard</span>
          <span>SPARQL</span>
          <span>Ontop</span>
          <span>Result</span>
        </div>
      </section>
    </div>
  )
}

export default App
