import type { DashboardSchema } from '@/shared/schema_types/dashboard'
import type { PresentationSchema } from '@/shared/schema_types/presentation'
import _mockRetail from './mock_dashboard.json'
import _mockPresentation from './mock_presentation.json'

export const MOCK_RETAIL_DASHBOARD = _mockRetail satisfies DashboardSchema
export const MOCK_RETAIL_PRESENTATION = _mockPresentation satisfies PresentationSchema
