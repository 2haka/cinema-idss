import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import Overview from './pages/Overview'
import Pricing from './pages/Pricing'
import ShowtimeDetail from './pages/ShowtimeDetail'
import Evaluation from './pages/Evaluation'
import KnowledgeBase from './pages/KnowledgeBase'
import DecisionLog from './pages/DecisionLog'
import About from './pages/About'

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Layout />}>
          <Route index          element={<Overview />} />
          <Route path="pricing" element={<Pricing />} />
          <Route path="pricing/:id" element={<ShowtimeDetail />} />
          <Route path="evaluation" element={<Evaluation />} />
          <Route path="knowledge"  element={<KnowledgeBase />} />
          <Route path="decisions"  element={<DecisionLog />} />
          <Route path="about"      element={<About />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
