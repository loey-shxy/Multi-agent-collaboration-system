<script setup lang="ts">
import { computed, ref, onMounted, onBeforeUnmount, watch } from 'vue'
import { init, use, graphic, type ECharts } from 'echarts/core'
import { LineChart, PieChart } from 'echarts/charts'
import { GridComponent, TooltipComponent } from 'echarts/components'
import { SVGRenderer } from 'echarts/renderers'
import { useCompany } from '../stores/company'
import { fmt } from '../composables/runs'

use([LineChart, PieChart, GridComponent, TooltipComponent, SVGRenderer])
const view = useCompany()
const trend = ref<HTMLElement>()
const pie = ref<HTMLElement>()
const highlighted = ref(-1)
let lineChart: ECharts, pieChart: ECharts
const palette = ['#5b50e8', '#20b49e', '#4995fb', '#f6a33f', '#dc699f', '#9861d9', '#327787']
const color = (i: number) => palette[i] || `hsl(${(i * 137.508) % 360},65%,55%)`
const stats = computed(() => {
  const roles = new Map<string, number>()
  let inputs = 0,
    outputs = 0,
    missing = 0
  const days = (view.company.tokenHistory || []).slice(-view.chartDays).map((d) => {
    let input = 0,
      output = 0
    for (const r of d.roles) {
      input += r.inputs
      output += r.outputs
      roles.set(r.role, (roles.get(r.role) || 0) + r.inputs + r.outputs)
    }
    inputs += input
    outputs += output
    missing += d.missing
    return { day: d.day, input, output, total: input + output, missing: d.missing }
  })
  const ranked = [...roles]
    .sort((a, b) => b[1] - a[1])
    .map(([name, value], i) => ({ name, value, itemStyle: { color: color(i) } }))
  return { days, inputs, outputs, total: inputs + outputs, missing, ranked }
})
function focus(i: number) {
  if (highlighted.value >= 0)
    pieChart.dispatchAction({ type: 'downplay', seriesIndex: 0, dataIndex: highlighted.value })
  highlighted.value = i
  if (i >= 0) pieChart.dispatchAction({ type: 'highlight', seriesIndex: 0, dataIndex: i })
}
function draw() {
  const { days, ranked } = stats.value
  const values = days.map((d) => d.total)
  // 使用四段等距刻度，保持不同周期下的纵轴读数易于比较。
  const max = Math.max(4, ...values),
    unit = 10 ** Math.floor(Math.log10(max / 4))
  const top = Math.ceil(max / 4 / unit) * unit * 4
  const ticks = Math.min(days.length, Math.max(2, Math.floor((lineChart.getWidth() - 30) / 53)))
  const indices = new Set(
    Array.from({ length: ticks }, (_, i) => Math.round(((days.length - 1) * i) / Math.max(1, ticks - 1))),
  )
  const label = { color: '#65738b', fontSize: 11, fontFamily: 'Segoe UI' }
  lineChart.setOption(
    {
      animation: false,
      grid: { left: 44, right: 22, top: 9, bottom: 31, outerBoundsMode: 'none' },
      tooltip: {
        backgroundColor: '#1f2940',
        borderWidth: 0,
        textStyle: { color: '#fff', fontSize: 12 },
        trigger: 'axis',
        confine: true,
        renderMode: 'richText',
        formatter: ([p]: { dataIndex: number }[]) => {
          const d = days[p.dataIndex]
          return (
            d.day +
            '\n合计　' +
            fmt(d.total) +
            ' Token\n输入　' +
            fmt(d.input) +
            '\n输出　' +
            fmt(d.output) +
            (d.missing ? '\n未上报　' + d.missing + ' 次' : '')
          )
        },
      },
      xAxis: {
        type: 'category',
        data: days.map((d) => d.day.slice(5).replace('-', '/')),
        boundaryGap: false,
        axisTick: { show: false },
        axisLine: { show: false },
        axisLabel: { ...label, margin: 12, interval: (i: number) => indices.has(i) },
      },
      yAxis: {
        type: 'value',
        max: top,
        interval: top / 4,
        axisLabel: {
          ...label,
          formatter: (n: number) => (n >= 1e6 ? n / 1e6 + 'M' : n >= 1000 ? n / 1000 + 'k' : fmt(n)),
        },
        splitLine: { lineStyle: { type: 'dashed', color: '#e5e9f2' } },
      },
      series: [
        {
          type: 'line',
          data: values,
          symbol: 'circle',
          symbolSize: (value: number) => (days.length === 7 || value ? 7.2 : 0),
          showAllSymbol: true,
          lineStyle: { color: palette[0], width: 2.6 },
          itemStyle: { color: 'white', borderWidth: 2, borderColor: palette[0] },
          areaStyle: {
            opacity: 1,
            color: new graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(104,96,239,.24)' },
              { offset: 1, color: 'rgba(104,96,239,.025)' },
            ]),
          },
        },
      ],
    },
    true,
  )
  pieChart.setOption(
    {
      animation: false,
      tooltip: {
        renderMode: 'richText',
        confine: true,
        formatter: (p: { name: string; value: number }) => p.name + ' · ' + fmt(p.value) + ' Token',
      },
      series: [
        {
          type: 'pie',
          radius: ['66%', '94%'],
          data: ranked,
          label: { show: false },
          emphasis: { scaleSize: 3 },
        },
      ],
    },
    true,
  )
}
const observer = new ResizeObserver(() => {
  lineChart.resize()
  pieChart.resize()
  draw()
})
onMounted(() => {
  lineChart = init(trend.value, null, { renderer: 'svg' })
  pieChart = init(pie.value, null, { renderer: 'svg' })
  pieChart.on('mouseover', (p) => {
    highlighted.value = p.dataIndex
  })
  pieChart.on('mouseout', () => {
    highlighted.value = -1
  })
  observer.observe(trend.value)
  observer.observe(pie.value)
  draw()
})
watch(stats, draw, { flush: 'post' })
onBeforeUnmount(() => {
  observer.disconnect()
  lineChart.dispose()
  pieChart.dispose()
})
</script>
<template>
  <section id="tokenCharts">
    <div class="heading">
      <h2>Token 消耗分析</h2>
      <div class="chartRange push" role="group" aria-label="统计周期">
        <button
          v-for="n in [7, 30]"
          :key="n"
          :aria-pressed="view.chartDays === n"
          @click="view.chartDays = n"
        >
          近 {{ n }} 天
        </button>
      </div>
    </div>
    <div class="chartBody">
      <div>
        <div class="row">
          <h3>消耗趋势</h3>
          <small class="push">
            输入
            <b>{{ fmt(stats.inputs) }}</b>
          </small>
          <small>
            输出
            <b>{{ fmt(stats.outputs) }}</b>
          </small>
        </div>
        <div id="dailyPlot" ref="trend" role="img" aria-label="每日输入与输出 Token 合计" />
        <div class="dayTargets">
          <span
            class="chartDay"
            tabindex="0"
            v-for="(d, i) in stats.days"
            :key="d.day"
            :aria-label="d.day + '，输入 ' + d.input + '，输出 ' + d.output + '，未上报 ' + d.missing + ' 次'"
            :style="{ left: (100 * i) / stats.days.length + '%', width: 100 / stats.days.length + '%' }"
            @focus="lineChart.dispatchAction({ type: 'showTip', seriesIndex: 0, dataIndex: i })"
            @blur="lineChart.dispatchAction({ type: 'hideTip' })"
          />
        </div>
      </div>
      <div class="pieBox">
        <h3>各岗位消耗占比</h3>
        <div v-show="stats.total" class="pieContent">
          <div class="ring">
            <div class="pieChart" ref="pie" />
            <small>总消耗</small>
            <strong>{{ fmt(stats.total) }}</strong>
          </div>
          <div class="roleKey">
            <div
              v-for="(r, i) in stats.ranked"
              :key="r.name"
              :class="{ hl: highlighted === i }"
              tabindex="0"
              @mouseenter="focus(i)"
              @mouseleave="focus(-1)"
              @focus="focus(i)"
              @blur="focus(-1)"
            >
              <i :style="{ background: color(i) }" />
              <span :title="r.name">{{ r.name }}</span>
              <b>{{ fmt(r.value) }}</b>
              <small>{{ ((r.value * 100) / stats.total || 0).toFixed(1) }}%</small>
            </div>
          </div>
        </div>
        <div v-if="!stats.total" class="empty">该时段暂无已上报的 Token 消耗</div>
      </div>
    </div>
    <small v-if="stats.missing" id="chartNote">
      统计已上报的输入与输出 Token，另有 {{ stats.missing }} 次调用用量未上报。
    </small>
  </section>
</template>
