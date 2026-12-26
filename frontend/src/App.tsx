import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuth } from './store/auth'

// Pages
import Landing from './pages/Landing'
import Login from './pages/Login'
import Register from './pages/Register'
import TrackOrder from './pages/TrackOrder'
import RiderHome from './pages/RiderHome'
import AdminDashboard from './pages/AdminDashboard'
import AiSupport from './pages/AiSupport'
import Developers from './pages/Developers'
import CustomerOrders from './pages/CustomerOrders'
import RestaurantBoard from './pages/RestaurantBoard'
import NotFound from './pages/NotFound'
import BecomeRider from './pages/BecomeRider'
import ForRestaurants from './pages/ForRestaurants'
import Restaurants from './pages/Restaurants'
import Checkout from './pages/Checkout'

function RequireRole({ role, children }: { role: string | string[]; children: React.ReactNode }) {
  const { user } = useAuth()
  if (!user) return <Navigate to="/login" replace />
  const roles = Array.isArray(role) ? role : [role]
  if (!roles.includes(user.role)) return <Navigate to="/" replace />
  return <>{children}</>
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route path="/become-a-rider" element={<BecomeRider />} />
      <Route path="/for-restaurants" element={<ForRestaurants />} />
      <Route path="/restaurants" element={<Restaurants />} />
      <Route path="/developers" element={<Developers />} />
      <Route path="/track/:orderId" element={<TrackOrder />} />
      <Route path="/support" element={
        <RequireRole role="customer"><AiSupport /></RequireRole>
      } />
      <Route path="/orders" element={
        <RequireRole role="customer"><CustomerOrders /></RequireRole>
      } />
      <Route path="/checkout/:restaurantId" element={
        <RequireRole role="customer"><Checkout /></RequireRole>
      } />
      <Route path="/rider" element={
        <RequireRole role="rider"><RiderHome /></RequireRole>
      } />
      <Route path="/admin" element={
        <RequireRole role="admin"><AdminDashboard /></RequireRole>
      } />
      <Route path="/restaurant" element={
        <RequireRole role="restaurant"><RestaurantBoard /></RequireRole>
      } />
      <Route path="*" element={<NotFound />} />
    </Routes>
  )
}
