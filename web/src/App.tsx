import { BrowserRouter, Routes, Route, Navigate, useParams } from 'react-router-dom'
import Landing from './pages/Landing'
import CustomerLayout from './components/CustomerLayout'
import ManagerLayout from './components/ManagerLayout'

// Customer pages
import Home from './pages/customer/Home'
import FilmPage from './pages/customer/FilmPage'
import SeatsPage from './pages/customer/SeatsPage'
import CheckoutPage from './pages/customer/CheckoutPage'
import TicketPage from './pages/customer/TicketPage'
import MyBookingsPage from './pages/customer/MyBookingsPage'

// Manager pages
import ManagerHomePage from './pages/manager/ManagerHome'
import BoardPage from './pages/manager/BoardPage'
import AnalysisPage from './pages/manager/AnalysisPage'
import ManagerFilmsPage from './pages/manager/ManagerFilmsPage'
import Evaluation from './pages/Evaluation'
import KnowledgeBase from './pages/KnowledgeBase'
import DecisionLog from './pages/DecisionLog'
import About from './pages/About'

/** Old planner links now open the one showtime page. */
function ShowtimeRedirect() {
  const { id } = useParams<{ id: string }>()
  return <Navigate to={`/manager/showtime/${id}`} replace />
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* Role selector landing page */}
        <Route path="/" element={<Landing />} />

        {/* Customer booking site */}
        <Route path="/customer" element={<CustomerLayout />}>
          <Route index element={<Home />} />
          <Route path="film/:id" element={<FilmPage />} />
          <Route path="showtime/:id/seats" element={<SeatsPage />} />
          <Route path="checkout" element={<CheckoutPage />} />
          <Route path="ticket/:ref" element={<TicketPage />} />
          <Route path="bookings" element={<MyBookingsPage />} />
        </Route>

        {/* Manager console */}
        <Route path="/manager" element={<ManagerLayout />}>
          <Route index element={<ManagerHomePage />} />
          <Route path="board" element={<BoardPage />} />
          <Route path="showtime/:id" element={<AnalysisPage />} />
          <Route path="films" element={<ManagerFilmsPage />} />
          <Route path="pricing" element={<Navigate to="/manager/board" replace />} />
          <Route path="pricing/:id" element={<ShowtimeRedirect />} />
          <Route path="evaluation" element={<Evaluation />} />
          <Route path="knowledge" element={<KnowledgeBase />} />
          <Route path="decisions" element={<DecisionLog />} />
          <Route path="about" element={<About />} />
        </Route>

        {/* Legacy routes redirect to manager */}
        <Route path="/pricing" element={<Navigate to="/manager/board" replace />} />
        <Route path="/evaluation" element={<Navigate to="/manager/evaluation" replace />} />
        <Route path="/knowledge" element={<Navigate to="/manager/knowledge" replace />} />
        <Route path="/decisions" element={<Navigate to="/manager/decisions" replace />} />
        <Route path="/about" element={<Navigate to="/manager/about" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
