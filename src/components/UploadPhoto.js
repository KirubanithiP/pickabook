import React, { useState } from "react";
import axios from "axios";

const API_BASE = process.env.REACT_APP_API_BASE || "http://localhost:8000/api";

export default function UploadPhoto() {
  const [file, setFile] = useState(null);
  const [resultUrl, setResultUrl] = useState(null);
  const [loading, setLoading] = useState(false);

  const onFileChange = (e) => {
    const f = e.target.files[0];
    if (!f) {
      setFile(null);
      return;
    }
    const allowed = ["image/jpeg", "image/png", "image/webp"];
    if (!allowed.includes(f.type)) {
      alert("Please upload a JPEG, PNG or WEBP image.");
      e.target.value = null;
      setFile(null);
      return;
    }
    const maxBytes = 10 * 1024 * 1024;
    if (f.size > maxBytes) {
      alert("File too large. Please use an image under 10MB.");
      e.target.value = null;
      setFile(null);
      return;
    }
    setFile(f);
  };

  const upload = async () => {
    if (!file) {
      alert("Please choose an image file first.");
      return;
    }
    setLoading(true);
    const fd = new FormData();
    fd.append("original", file);
    try {
      const res = await axios.post(`${API_BASE}/upload/`, fd);
      pollResult(res.data.id);
    } catch (err) {
      console.error("Upload error:", err);
      const msg = err?.response?.data || err.message;
      alert("Upload failed: " + JSON.stringify(msg));
      setLoading(false);
    }
  };

  const pollResult = (id) => {
    const interval = setInterval(async () => {
      try {
        const r = await axios.get(`${API_BASE}/jobs/${id}/`);
        if (r.data.status === "done") {
          clearInterval(interval);
          setResultUrl(r.data.result);
          setLoading(false);
        } else if (r.data.status === "failed") {
          clearInterval(interval);
          alert("Processing failed. Check server logs.");
          setLoading(false);
        }
      } catch (err) {
        clearInterval(interval);
        setLoading(false);
      }
    }, 1500);
  };

  return (
    <div>
      <input type="file" accept="image/*" onChange={onFileChange} />
      <button onClick={upload} disabled={!file || loading} style={{ marginLeft: 8 }}>
        {loading ? "Processing..." : "Upload & Personalise"}
      </button>

      {resultUrl && (
        <div style={{ marginTop: 18 }}>
          <h3>Result</h3>
          <img src={resultUrl} alt="result" style={{ maxWidth: 600 }} />
          <div style={{ marginTop: 8 }}>
            <a href={resultUrl} download="personalised.png">Download result</a>
          </div>
        </div>
      )}
    </div>
  );
}