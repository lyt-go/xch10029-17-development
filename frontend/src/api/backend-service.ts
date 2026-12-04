import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type { ActionResult, EntryRow, OverviewResult, PageResult } from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters)
  query.set('size', '200')
  const items: EntryRow[] = []
  for (let page = 1; ; page++) {
    query.set('page', String(page))
    const response = await request(`/api/${key}?${query}`)
    if (!response.ok) throw new Error('业务数据读取失败')
    const result: PageResult = await response.json()
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) {
      return { ...result, items, total: items.length }
    }
  }
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

export async function exportPlanSegments(
  id: number,
  slot: string,
): Promise<ActionResult> {
  const response = await request(`/api/emergency_plan/${id}/export-segments`, {
    method: 'POST',
    body: JSON.stringify({ 巡查时段: slot }),
  })
  return await response.json()
}

export async function downloadPackage(id: number, team: string): Promise<ActionResult> {
  const response = await request(`/api/patrol_package/${id}/download`, {
    method: 'POST',
    body: JSON.stringify({ 班组: team }),
  })
  return await response.json()
}

export async function readPackageFile(
  id: number,
): Promise<{ package: EntryRow; content: string }> {
  const response = await request(`/api/patrol_package/${id}/file`)
  if (!response.ok) throw new Error('方案包文件回读失败')
  return await response.json()
}

export async function departSignoff(id: number, segment: string): Promise<ActionResult> {
  const response = await request(`/api/package_signoff/${id}/depart`, {
    method: 'POST',
    body: JSON.stringify({ 分段编号: segment }),
  })
  return await response.json()
}
