import { useCallback, useEffect, useState } from 'react'
import { Route, Routes } from 'react-router-dom'
import { activateModel, getModels } from './api/client'
import AppShell from './layout/AppShell'
import AboutPage from './pages/AboutPage'
import DatasetPage from './pages/DatasetPage'
import DetectPage from './pages/DetectPage'
import EvaluationPage from './pages/EvaluationPage'
import HistoryPage from './pages/HistoryPage'
import ModelsPage from './pages/ModelsPage'
import RecordDetailPage from './pages/RecordDetailPage'
import StatsPage from './pages/StatsPage'
import { ToastViewport } from './components/Toast'
import type { ModelListResponse } from './types'

export default function App() {
  const [models, setModels] = useState<ModelListResponse | null>(null)

  const loadModels = useCallback(async () => {
    try {
      setModels(await getModels())
    } catch {
      setModels(null)
    }
  }, [])

  const changeModel = useCallback(
    async (name: string) => {
      await activateModel(name)
      await loadModels()
    },
    [loadModels],
  )

  useEffect(() => {
    document.title = 'BikeVision · 基于 YOLO 的自行车检测'
    void loadModels()
  }, [loadModels])

  return (
    <>
      <Routes>
        <Route element={<AppShell />}>
          <Route
            path="/"
            element={
              <DetectPage
                models={models}
                activeModel={models?.active.name ?? ""}
                onModelChange={changeModel}
              />
            }
          />
          <Route path="/history" element={<HistoryPage />} />
          <Route path="/history/:id" element={<RecordDetailPage />} />
          <Route path="/stats" element={<StatsPage />} />
          <Route path="/evaluation" element={<EvaluationPage />} />
          <Route path="/dataset" element={<DatasetPage />} />
          <Route path="/models" element={<ModelsPage models={models} reload={loadModels} />} />
          <Route path="/about" element={<AboutPage />} />
        </Route>
      </Routes>
      <ToastViewport />
    </>
  )
}
