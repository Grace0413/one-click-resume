import Dashboard from "./Dashboard";
import applications from "./applications-data.json";

export default function Home() {
  return <Dashboard applications={applications} />;
}
