import type { EChartsOption } from 'echarts'

// Renders an ECharts option to a base64 PNG by spinning up an off-screen canvas.
// Must only be called client-side (requires document).
export async function renderChartToBase64(
  option: EChartsOption,
  width: number,
  height: number,
  bgColor = 'transparent'
): Promise<string> {
  // echarts uses named exports, not export default — import the namespace directly
  const echarts = await import('echarts')

  const container = document.createElement('div')
  Object.assign(container.style, {
    position: 'fixed',
    left: '-9999px',
    top: '0px',
    width: `${width}px`,
    height: `${height}px`,
    visibility: 'hidden',
    pointerEvents: 'none',
  })
  document.body.appendChild(container)

  const chart = echarts.init(container, null, {
    renderer: 'canvas',
    width,
    height,
    devicePixelRatio: 2,
  })
  chart.setOption(option)

  // Allow one animation frame for initial render
  await new Promise<void>(resolve => setTimeout(resolve, 150))

  const dataUrl = chart.getDataURL({
    type: 'png',
    pixelRatio: 2,
    backgroundColor: bgColor,
  })

  chart.dispose()
  document.body.removeChild(container)

  return dataUrl
}
