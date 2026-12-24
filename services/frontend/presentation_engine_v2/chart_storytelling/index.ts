// Chart storytelling now lives in the shared chart layer (dashboard_v2/charts) so
// dashboards and presentations consume one implementation. This module re-exports it
// for presentation-side call sites.

export { applyChartStory, applyForecastGlow } from '@/dashboard_v2/charts'
