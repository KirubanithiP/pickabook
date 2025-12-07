import React from "react";
import UploadPhoto from "./components/UploadPhoto";

export default function App() {
  return (
    <div style={{ fontFamily: "Arial, sans-serif", padding: 24 }}>
      <h1>Pickabook — Personalise Illustration (Demo)</h1>
      <p>Upload a child's photo, and the system will detect the face, stylise it, and insert it into the template.</p>
      <UploadPhoto />
    </div>
  );
}