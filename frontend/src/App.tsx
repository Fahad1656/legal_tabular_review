import { useMemo, useState, useEffect } from "react";
import "./App.css";

type UploadedFile = {
  filename: string;
  file_path: string;
  size: number;
};

type ExtractResult = {
  success: boolean;
  filename?: string;
  document_id?: string;
  extraction_timestamp?: string;
  fields_count?: number;
  json_file?: string;
  error?: string;
};

type ExtractedListItem = {
  filename: string;
  size: number;
};

type ExtractedField = {
  field_name: string;
  value: string;
  citation: string;
  confidence: string;
  notes?: string;
};

type ExtractedDocument = {
  document_id: string;
  extraction_timestamp: string;
  fields: ExtractedField[];
  filename?: string;
};

const API_BASE = import.meta.env?.VITE_API_BASE || "http://localhost:8000";

export default function App() {
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [uploadedFiles, setUploadedFiles] = useState<UploadedFile[]>([]);
  const [selectedUploaded, setSelectedUploaded] = useState<string[]>([]);
  const [extractedList, setExtractedList] = useState<ExtractedListItem[]>([]);
  const [activeDoc, setActiveDoc] = useState<ExtractedDocument | null>(null);
  const [comparisonDocs, setComparisonDocs] = useState<ExtractedDocument[]>([]);
  const [generatedDocs, setGeneratedDocs] = useState<ExtractedDocument[]>([]);
  const [viewingDocId, setViewingDocId] = useState<string | null>(null);
  const [generatedFilenames, setGeneratedFilenames] = useState<Set<string>>(new Set());

  const [isUploading, setIsUploading] = useState(false);
  const [isExtracting, setIsExtracting] = useState(false);
  const [isLoadingExtracted, setIsLoadingExtracted] = useState(false);
  const [isLoadingComparison, setIsLoadingComparison] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const hasUploaded = uploadedFiles.length > 0;
  const hasExtracted = extractedList.length > 0;
  const canCompare = generatedDocs.length >= 2;

  // Load extracted files on component mount
  useEffect(() => {
    fetchExtractedList();
  }, []);

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const files = event.target.files ? Array.from(event.target.files) : [];
    setSelectedFiles(files.slice(0, 6));
  };

  const uploadFiles = async () => {
    if (selectedFiles.length === 0) {
      setStatusMessage("Please choose up to 6 files to upload.");
      return;
    }

    setIsUploading(true);
    setStatusMessage(null);
    try {
      const formData = new FormData();
      selectedFiles.forEach((file) => formData.append("files", file));

      const response = await fetch(`${API_BASE}/upload`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || "Upload failed");
      }

      const data = await response.json();
      setUploadedFiles(data.files || []);
      setSelectedUploaded([]);
      setSelectedFiles([]);
      setStatusMessage("Upload successful. Select files to extract.");
    } catch (error) {
      setStatusMessage(error instanceof Error ? error.message : "Upload failed");
    } finally {
      setIsUploading(false);
    }
  };

  const toggleUploadedSelection = (filename: string) => {
    setSelectedUploaded((prev) =>
      prev.includes(filename)
        ? prev.filter((name) => name !== filename)
        : [...prev, filename],
    );
  };

  const selectAllUploaded = () => {
    setSelectedUploaded(uploadedFiles.map((file) => file.filename));
  };

  const clearUploadedSelection = () => {
    setSelectedUploaded([]);
  };

  const extractSelected = async (extractAll: boolean) => {
    const file_names = extractAll
      ? uploadedFiles.map((file) => file.filename)
      : selectedUploaded;

    if (file_names.length === 0) {
      setStatusMessage("Select files to extract or choose Extract All.");
      return;
    }

    setIsExtracting(true);
    setStatusMessage(null);
    try {
      const response = await fetch(`${API_BASE}/extract`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ file_names }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Extraction failed");
      }

      const results = data.results as ExtractResult[];
      const failed = results.filter((result) => !result.success);
      const succeededFiles = results
        .filter((result) => result.success)
        .map((result) => result.filename)
        .filter(Boolean) as string[];

      setUploadedFiles((prev) =>
        prev.filter((file) => !succeededFiles.includes(file.filename)),
      );
      setSelectedUploaded([]);
      await fetchExtractedList();

      if (failed.length > 0) {
        const failedFileNames = failed.map(f => f.filename).join(', ');
        const errors = failed.map(f => `${f.filename}: ${f.error}`).join('\\n');
        setStatusMessage(
          `Extraction completed: ${data.successful} succeeded, ${failed.length} failed.\\nFailed files: ${failedFileNames}`,
        );
        console.error('Extraction errors:', errors);
      } else {
        setStatusMessage("Extraction completed successfully.");
      }
    } catch (error) {
      setStatusMessage(
        error instanceof Error ? error.message : "Extraction failed",
      );
    } finally {
      setIsExtracting(false);
    }
  };

  const fetchExtractedList = async () => {
    setIsLoadingExtracted(true);
    try {
      const response = await fetch(`${API_BASE}/extracted`);
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Failed to load extracted files");
      }
      setExtractedList(data.files || []);
    } catch (error) {
      setStatusMessage(
        error instanceof Error
          ? error.message
          : "Failed to load extracted files",
      );
    } finally {
      setIsLoadingExtracted(false);
    }
  };

  const fetchExtractedDocument = async (filename: string) => {
    try {
      const response = await fetch(
        `${API_BASE}/extracted?filename=${encodeURIComponent(filename)}`,
      );
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || "Failed to fetch document");
      }
      const doc = { ...data, filename } as ExtractedDocument;
      setGeneratedDocs((prev) => {
        const exists = prev.find((d) => d.document_id === doc.document_id);
        if (exists) return prev;
        return [...prev, doc];
      });
      setGeneratedFilenames((prev) => new Set(prev).add(filename));
      setViewingDocId(doc.document_id);
      setActiveDoc(doc);
    } catch (error) {
      setStatusMessage(
        error instanceof Error ? error.message : "Failed to fetch document",
      );
    }
  };

  const deleteExtractedFile = async (filename: string) => {
    if (!confirm(`Delete ${filename}?`)) return;

    try {
      const response = await fetch(
        `${API_BASE}/extracted/${encodeURIComponent(filename)}`,
        { method: "DELETE" }
      );
      
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || "Failed to delete file");
      }

      // Remove from all state
      setExtractedList((prev) => prev.filter((f) => f.filename !== filename));
      setGeneratedFilenames((prev) => {
        const newSet = new Set(prev);
        newSet.delete(filename);
        return newSet;
      });
      setGeneratedDocs((prev) => 
        prev.filter((doc) => !doc.document_id.includes(filename.replace(".json", "")))
      );
      
      // Clear active view if deleted file was being viewed
      if (activeDoc && activeDoc.document_id.includes(filename.replace(".json", ""))) {
        setActiveDoc(null);
        setViewingDocId(null);
      }
      
      // Clear comparison if it includes the deleted file
      if (comparisonDocs.some(doc => doc.document_id.includes(filename.replace(".json", "")))) {
        setComparisonDocs([]);
      }

      setStatusMessage(`${filename} deleted successfully.`);
    } catch (error) {
      setStatusMessage(
        error instanceof Error ? error.message : "Failed to delete file"
      );
    }
  };

  const deleteAllExtracted = async () => {
    if (extractedList.length === 0) {
      setStatusMessage("No extracted files to delete.");
      return;
    }

    if (!confirm(`Delete all ${extractedList.length} extracted files? This cannot be undone.`)) {
      return;
    }

    try {
      const response = await fetch(`${API_BASE}/extracted/all`, {
        method: "DELETE"
      });
      
      if (!response.ok) {
        const error = await response.json();
        throw new Error(error.detail || "Failed to delete all files");
      }

      // Clear all state
      setExtractedList([]);
      setGeneratedFilenames(new Set());
      setGeneratedDocs([]);
      setActiveDoc(null);
      setViewingDocId(null);
      setComparisonDocs([]);

      const data = await response.json();
      setStatusMessage(`Successfully deleted ${data.deleted_count} files.`);
    } catch (error) {
      setStatusMessage(
        error instanceof Error ? error.message : "Failed to delete all files"
      );
    }
  };

  const downloadTable = async (filename: string, format: string) => {
    try {
      const response = await fetch(
        `${API_BASE}/download/${encodeURIComponent(filename)}/${format}`
      );
      
      if (!response.ok) {
        throw new Error("Download failed");
      }

      // Create blob and download
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${filename.replace('.json', '')}.${format}`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
      
      setStatusMessage(`Downloaded ${filename} as ${format.toUpperCase()}`);
    } catch (error) {
      setStatusMessage(
        error instanceof Error ? error.message : "Download failed"
      );
    }
  };

  const downloadComparison = async (format: string) => {
    try {
      const filenames = comparisonDocs.map(doc => doc.filename).filter(Boolean);
      
      if (filenames.length === 0) {
        setStatusMessage("No files to download");
        return;
      }

      const response = await fetch(
        `${API_BASE}/download/comparison/${format}`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ filenames })
        }
      );
      
      if (!response.ok) {
        throw new Error("Download failed");
      }

      // Create blob and download
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `comparison.${format}`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
      
      setStatusMessage(`Downloaded comparison as ${format.toUpperCase()}`);
    } catch (error) {
      setStatusMessage(
        error instanceof Error ? error.message : "Download failed"
      );
    }
  };

  const generateComparison = async () => {
    if (generatedDocs.length < 2) {
      setStatusMessage("Please generate at least 2 tables for comparison.");
      return;
    }

    setIsLoadingComparison(true);
    setStatusMessage(null);
    try {
      setComparisonDocs(generatedDocs);
      setStatusMessage(null);
    } catch (error) {
      setStatusMessage(
        error instanceof Error
          ? error.message
          : "Failed to build comparison table",
      );
    } finally {
      setIsLoadingComparison(false);
    }
  };

  const comparisonFields = useMemo(() => {
    const uniqueFields = new Set<string>();
    comparisonDocs.forEach((doc) =>
      doc.fields.forEach((field) => uniqueFields.add(field.field_name)),
    );
    return Array.from(uniqueFields).sort();
  }, [comparisonDocs]);

  return (
    <div className="app">
      <header className="hero">
        <div>
          <p className="eyebrow">Legal Tabular Review</p>
          <h1>Legal Document Extraction & Review</h1>
          <p className="subtitle">
            Upload legal documents, extract structured fields, and compare
            documents side-by-side with citations and confidence.
          </p>
        </div>
      </header>

      <section className="panel">
        <h2>1. Upload legal documents</h2>
        <p className="helper">
          Upload up to 6 PDF/HTML documents. They will be stored in the data
          folder until extracted.
        </p>
        <div className="upload-row">
          <input
            type="file"
            multiple
            accept=".pdf,.html,.htm,.txt,.doc,.docx"
            onChange={handleFileChange}
          />
          <button
            className="primary"
            onClick={uploadFiles}
            disabled={isUploading || selectedFiles.length === 0}
          >
            {isUploading ? "Uploading..." : "Upload"}
          </button>
        </div>
        <div className="chips">
          {selectedFiles.map((file) => (
            <span key={file.name} className="chip">
              {file.name}
            </span>
          ))}
        </div>
      </section>

      <section className="panel">
        <h2>2. Select files to extract key fields</h2>
        <p className="helper">
          Choose specific files or extract all. Extracted files are deleted from
          the upload list.
        </p>
        <div className="toolbar">
          <button
            className="secondary"
            onClick={selectAllUploaded}
            disabled={!hasUploaded}
          >
            Select all
          </button>
          <button
            className="ghost"
            onClick={clearUploadedSelection}
            disabled={selectedUploaded.length === 0}
          >
            Clear selection
          </button>
          <div className="spacer" />
          <button
            className="primary"
            onClick={() => extractSelected(false)}
            disabled={isExtracting || selectedUploaded.length === 0}
          >
            {isExtracting ? "Extracting..." : "Extract selected"}
          </button>
          <button
            className="primary outline"
            onClick={() => extractSelected(true)}
            disabled={isExtracting || !hasUploaded}
          >
            Extract all
          </button>
        </div>
        <div className="list">
          {uploadedFiles.length === 0 && (
            <p className="empty">No uploaded files yet.</p>
          )}
          {uploadedFiles.map((file) => (
            <label key={file.filename} className="list-item">
              <input
                type="checkbox"
                checked={selectedUploaded.includes(file.filename)}
                onChange={() => toggleUploadedSelection(file.filename)}
              />
              <span>{file.filename}</span>
              <span className="muted">{(file.size / 1024).toFixed(1)} KB</span>
            </label>
          ))}
        </div>
      </section>

      <section className="panel">
        <div className="panel-header">
          <div>
            <h2>3. Extracted documents</h2>
            <p className="helper">
              Generate a table for each document or build a side-by-side
              comparison.
            </p>
          </div>
          <button
            className="ghost"
            onClick={deleteAllExtracted}
            disabled={extractedList.length === 0}
            style={{ color: '#ef4444', borderColor: '#ef4444' }}
          >
            Delete All
          </button>
        </div>
        <div className="list">
          {extractedList.length === 0 && (
            <p className="empty">No extracted files yet.</p>
          )}
          {extractedList.map((file) => {
            const isGenerated = generatedFilenames.has(file.filename);
            return (
              <div key={file.filename} className="list-item">
                <div>
                  <strong>{file.filename}</strong>
                  <div className="muted">
                    {(file.size / 1024).toFixed(1)} KB
                  </div>
                </div>
                <div className="list-item-actions">
                  <button
                    className="primary outline"
                    onClick={() => fetchExtractedDocument(file.filename)}
                    disabled={isGenerated}
                  >
                    {isGenerated ? "Table generated" : "Generate table"}
                  </button>
                  <button
                    className="delete-btn"
                    onClick={() => deleteExtractedFile(file.filename)}
                    title="Delete file"
                  >
                    ✕
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        {generatedDocs.length > 0 && (
          <div className="generated-tables">
            <h3>View generated tables</h3>
            <div className="table-tabs">
              {generatedDocs.map((doc) => (
                <button
                  key={doc.document_id}
                  className={viewingDocId === doc.document_id ? "tab active" : "tab"}
                  onClick={() => {
                    setComparisonDocs([]);
                    setActiveDoc(doc);
                    setViewingDocId(doc.document_id);
                  }}
                >
                  {doc.document_id}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="comparison">
          <button
            className="secondary"
            onClick={generateComparison}
            disabled={isLoadingComparison || !canCompare}
          >
            {isLoadingComparison
              ? "Building comparison..."
              : "Show side-by-side comparison"}
          </button>
          {generatedDocs.length === 1 && (
            <p className="helper" style={{ marginTop: '8px', marginBottom: '0' }}>
              Generate at least one more table to enable comparison.
            </p>
          )}
        </div>
      </section>

      {statusMessage && <div className="status">{statusMessage}</div>}

      {comparisonDocs.length > 0 ? (
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2>Side-by-side comparison</h2>
              <p className="helper">
                Compare all extracted documents field-by-field.
              </p>
            </div>
            <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
              <button
                className="secondary"
                onClick={() => downloadComparison('csv')}
              >
                Download CSV
              </button>
              <button
                className="secondary"
                onClick={() => downloadComparison('xlsx')}
              >
                Download XLSX
              </button>
              <button
                className="secondary"
                onClick={() => downloadComparison('pdf')}
              >
                Download PDF
              </button>
              <button
                className="ghost"
                onClick={() => setComparisonDocs([])}
              >
                Close
              </button>
            </div>
          </div>
          <div className="table-wrapper">
            <table className="comparison-table">
              <thead>
                <tr>
                  <th>Field</th>
                  {comparisonDocs.map((doc) => (
                    <th key={doc.document_id}>{doc.document_id}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {comparisonFields.map((fieldName) => (
                  <tr key={fieldName}>
                    <td>{fieldName}</td>
                    {comparisonDocs.map((doc) => {
                      const match = doc.fields.find(
                        (field) => field.field_name === fieldName,
                      );
                      return (
                        <td key={`${doc.document_id}-${fieldName}`}>
                          <div className="cell-value">
                            {match?.value || "Not Found"}
                          </div>
                          <div className="cell-meta">
                            {match?.citation || "N/A"} •
                            {match?.confidence || "N/A"}
                          </div>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : activeDoc ? (
        <section className="panel">
          <div className="panel-header">
            <div>
              <h2>Document table</h2>
              <p className="helper">
                {activeDoc.document_id} • {activeDoc.extraction_timestamp}
              </p>
            </div>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button
                className="secondary"
                onClick={() => downloadTable(activeDoc.filename || 'document.json', 'csv')}
                disabled={!activeDoc.filename}
              >
                Download CSV
              </button>
              <button
                className="secondary"
                onClick={() => downloadTable(activeDoc.filename || 'document.json', 'xlsx')}
                disabled={!activeDoc.filename}
              >
                Download XLSX
              </button>
              <button
                className="secondary"
                onClick={() => downloadTable(activeDoc.filename || 'document.json', 'pdf')}
                disabled={!activeDoc.filename}
              >
                Download PDF
              </button>
            </div>
          </div>
          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>Field</th>
                  <th>Value</th>
                  <th>Citation</th>
                  <th>Confidence</th>
                  <th>Notes</th>
                </tr>
              </thead>
              <tbody>
                {activeDoc.fields.map((field) => (
                  <tr key={field.field_name}>
                    <td>{field.field_name}</td>
                    <td>{field.value}</td>
                    <td>{field.citation}</td>
                    <td>
                      <span className={`badge ${field.confidence.toLowerCase()}`}>
                        {field.confidence}
                      </span>
                    </td>
                    <td>{field.notes || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}
    </div>
  );
}
