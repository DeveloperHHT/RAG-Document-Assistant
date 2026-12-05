import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import Ask from './pages/Ask'
import Library from './pages/Library'
import Quality from './pages/Quality'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Ask />} />
        <Route path="library" element={<Library />} />
        <Route path="quality" element={<Quality />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
