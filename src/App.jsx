import { BrowserRouter, Route, Routes } from "react-router-dom";
import Landing from "./pages/Landing";
import Login from "./pages/app/Login";
import TeacherApp from "./pages/app/TeacherApp";
import StudentApp from "./pages/app/StudentApp";
import AdminApp from "./pages/app/AdminApp";
import NotFound from "./pages/app/NotFound";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/teacher/*" element={<TeacherApp />} />
        <Route path="/student/*" element={<StudentApp />} />
        <Route path="/admin/*" element={<AdminApp />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </BrowserRouter>
  );
}
