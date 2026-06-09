import { Link, useLocation, Outlet } from "react-router-dom";

const navItems = [
  { to: "/", label: "Dashboard" },
  { to: "/tasks/new", label: "New Task" },
  { to: "/content-tasks/new", label: "New Content Task" },
  { to: "/devices", label: "Devices" },
];

export default function Layout() {
  const location = useLocation();

  return (
    <div style={{ minHeight: "100vh", background: "#f5f5f5" }}>
      <header style={{ background: "#1a1a2e", color: "#fff", padding: "0 24px", display: "flex", alignItems: "center", height: 56, gap: 32 }}>
        <h1 style={{ fontSize: 18, fontWeight: 700, margin: 0 }}>Android AI Automation</h1>
        <nav style={{ display: "flex", gap: 8 }}>
          {navItems.map((item) => (
            <Link
              key={item.to}
              to={item.to}
              style={{
                color: location.pathname === item.to ? "#4fc3f7" : "#ccc",
                textDecoration: "none",
                padding: "6px 12px",
                borderRadius: 6,
                fontSize: 14,
                background: location.pathname === item.to ? "rgba(79,195,247,0.1)" : "transparent",
              }}
            >
              {item.label}
            </Link>
          ))}
        </nav>
      </header>
      <main style={{ padding: 24, maxWidth: 1400, margin: "0 auto" }}>
        <Outlet />
      </main>
    </div>
  );
}
