import { useEffect, useRef, useState } from 'react'
import * as d3 from 'd3'

const colorMap = {
  Class: '#1f4e4a',
  DatatypeProperty: '#e9724c',
  ObjectProperty: '#7b2d8e',
  Unknown: '#666666'
}

function TboxGraph({ graphData, loading, onRefresh }) {
  const containerRef = useRef(null)
  const svgRef = useRef(null)
  const [selected, setSelected] = useState(null)

  useEffect(() => {
    if (!graphData || !containerRef.current || !svgRef.current) {
      return
    }

    const { nodes = [], edges = [] } = graphData
    if (!nodes.length) {
      return
    }

    const width = containerRef.current.clientWidth
    const height = containerRef.current.clientHeight
    const svg = d3.select(svgRef.current)

    svg.attr('width', width).attr('height', height)
    svg.selectAll('*').remove()

    const g = svg.append('g')

    svg.call(
      d3
        .zoom()
        .scaleExtent([0.4, 2.5])
        .on('zoom', (event) => {
          g.attr('transform', event.transform)
        })
    )

    const markerId = 'arrowhead'
    svg
      .append('defs')
      .append('marker')
      .attr('id', markerId)
      .attr('viewBox', '0 -5 10 10')
      .attr('refX', 16)
      .attr('refY', 0)
      .attr('markerWidth', 6)
      .attr('markerHeight', 6)
      .attr('orient', 'auto')
      .append('path')
      .attr('d', 'M0,-5L10,0L0,5')
      .attr('fill', '#9aa0a6')

    const simulation = d3
      .forceSimulation(nodes)
      .force(
        'link',
        d3
          .forceLink(edges)
          .id((d) => d.id)
          .distance((d) => (d.type === 'DatatypeProperty' ? 120 : 180))
      )
      .force('charge', d3.forceManyBody().strength(-260))
      .force('center', d3.forceCenter(width / 2, height / 2))
      .force('collide', d3.forceCollide(32))

    const link = g
      .append('g')
      .selectAll('line')
      .data(edges)
      .enter()
      .append('line')
      .attr('stroke', '#9aa0a6')
      .attr('stroke-width', 1.5)
      .attr('stroke-dasharray', (d) => (d.type === 'DatatypeProperty' ? '4 4' : '0'))
      .attr('marker-end', `url(#${markerId})`)
      .style('cursor', 'pointer')
      .on('click', (_, d) => {
        setSelected({ kind: 'edge', data: d })
      })

    const node = g
      .append('g')
      .selectAll('circle')
      .data(nodes)
      .enter()
      .append('circle')
      .attr('r', (d) => (d.type === 'Class' ? 12 : 9))
      .attr('fill', (d) => colorMap[d.type] || colorMap.Unknown)
      .attr('stroke', '#fff')
      .attr('stroke-width', 2)
      .style('cursor', 'pointer')
      .call(
        d3
          .drag()
          .on('start', (event, d) => {
            if (!event.active) simulation.alphaTarget(0.3).restart()
            d.fx = d.x
            d.fy = d.y
          })
          .on('drag', (event, d) => {
            d.fx = event.x
            d.fy = event.y
          })
          .on('end', (event, d) => {
            if (!event.active) simulation.alphaTarget(0)
            d.fx = null
            d.fy = null
          })
      )
      .on('click', (_, d) => {
        setSelected({ kind: 'node', data: d })
      })

    const labels = g
      .append('g')
      .selectAll('text')
      .data(nodes)
      .enter()
      .append('text')
      .text((d) => d.name)
      .attr('font-size', '12px')
      .attr('fill', '#333')
      .attr('dx', 14)
      .attr('dy', 4)
      .style('font-family', 'Work Sans, sans-serif')
      .style('pointer-events', 'none')

    const edgeLabels = g
      .append('g')
      .selectAll('text')
      .data(edges)
      .enter()
      .append('text')
      .text((d) => d.label)
      .attr('font-size', '11px')
      .attr('fill', '#555')
      .attr('text-anchor', 'middle')
      .style('pointer-events', 'none')

    simulation.on('tick', () => {
      link
        .attr('x1', (d) => d.source.x)
        .attr('y1', (d) => d.source.y)
        .attr('x2', (d) => d.target.x)
        .attr('y2', (d) => d.target.y)

      node.attr('cx', (d) => d.x).attr('cy', (d) => d.y)

      labels.attr('x', (d) => d.x).attr('y', (d) => d.y)

      edgeLabels
        .attr('x', (d) => (d.source.x + d.target.x) / 2)
        .attr('y', (d) => (d.source.y + d.target.y) / 2)
    })

    return () => {
      simulation.stop()
    }
  }, [graphData])

  return (
    <div className="tbox-graph-panel">
      <div className="tbox-graph-header">
        <div>
          <strong>TBox 可视化</strong>
          <span>Classes & Properties</span>
        </div>
        <button type="button" onClick={onRefresh} disabled={loading}>
          {loading ? '刷新中...' : '刷新'}
        </button>
      </div>
      <div className="tbox-graph-body" ref={containerRef}>
        {graphData && graphData.nodes?.length ? (
          <svg ref={svgRef} className="tbox-graph-svg" />
        ) : (
          <div className="tbox-graph-empty">
            {loading ? '加载中...' : '暂无可视化内容'}
          </div>
        )}
      </div>
      {selected && (
        <div className="tbox-graph-detail">
          {selected.kind === 'node' ? (
            <>
              <strong>节点</strong>
              <p>名称：{selected.data.name}</p>
              <p>类型：{selected.data.type}</p>
            </>
          ) : (
            <>
              <strong>关系</strong>
              <p>{selected.data.label}</p>
              <p>类型：{selected.data.type}</p>
            </>
          )}
        </div>
      )}
    </div>
  )
}

export default TboxGraph
