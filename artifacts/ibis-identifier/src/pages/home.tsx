import React, { useState, useRef, useCallback } from "react";
import { useDetectSpecies } from "@workspace/api-client-react";
import { DetectedSpecies } from "@workspace/api-zod/src/generated/types";
import { UploadCloud, PawPrint, RefreshCw, AlertCircle, CheckCircle2, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { cn } from "@/lib/utils";

const TAXONOMIC_COLORS: Record<string, string> = {
  Mammal: "bg-amber-500/20 text-amber-500 border-amber-500/30",
  Reptile: "bg-emerald-500/20 text-emerald-500 border-emerald-500/30",
  Insect: "bg-lime-500/20 text-lime-500 border-lime-500/30",
  Bird: "bg-sky-500/20 text-sky-500 border-sky-500/30",
  Amphibian: "bg-teal-500/20 text-teal-500 border-teal-500/30",
  Arachnid: "bg-purple-500/20 text-purple-500 border-purple-500/30",
  Human: "bg-slate-500/20 text-slate-400 border-slate-500/30",
  Unknown: "bg-red-500/20 text-red-500 border-red-500/30",
};

const getTaxonomicColor = (group: string) => {
  return TAXONOMIC_COLORS[group] || TAXONOMIC_COLORS.Unknown;
};

export default function Home() {
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const detectMutation = useDetectSpecies();

  const handleFileChange = (selectedFile: File | null) => {
    if (selectedFile) {
      if (selectedFile.size > 200 * 1024 * 1024) {
        alert("File too large. Maximum size is 200MB.");
        return;
      }
      setFile(selectedFile);
      const url = URL.createObjectURL(selectedFile);
      setPreviewUrl(url);
      
      // Auto-submit
      const formData = new FormData();
      formData.append('image', selectedFile);
      detectMutation.mutate({ data: formData as any });
    }
  };

  const onDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(true);
  }, []);

  const onDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
  }, []);

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFileChange(e.dataTransfer.files[0]);
    }
  }, []);

  const handleReset = () => {
    setFile(null);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
    detectMutation.reset();
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const results = detectMutation.data;

  return (
    <div className="min-h-screen bg-[#1a1a1a] text-slate-100 flex flex-col items-center py-12 px-4 sm:px-6 lg:px-8 font-sans selection:bg-red-500/30">
      
      {/* Header */}
      <div className="text-center max-w-3xl mx-auto mb-10">
        <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-red-600 mb-6 shadow-[0_0_30px_rgba(220,38,38,0.4)]">
          <PawPrint className="w-8 h-8 text-white" />
        </div>
        <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-white mb-4">
          IBIS Wildlife Species Identifier
        </h1>
        <p className="text-lg text-slate-400 max-w-xl mx-auto">
          Upload a clear image. The AI will detect and identify multiple species from the Indian subcontinent.
        </p>
      </div>

      {/* Main Content Area */}
      <div className="w-full max-w-4xl mx-auto space-y-8">
        
        {/* Upload Zone */}
        {!results && !detectMutation.isPending && (
          <div className="animate-in fade-in slide-in-from-bottom-4 duration-500">
            <div
              onClick={() => fileInputRef.current?.click()}
              onDragOver={onDragOver}
              onDragLeave={onDragLeave}
              onDrop={onDrop}
              className={cn(
                "relative border-2 border-dashed rounded-xl p-12 flex flex-col items-center justify-center text-center cursor-pointer transition-all duration-300 group overflow-hidden bg-[#222]",
                isDragging ? "border-red-500 bg-red-500/5" : "border-slate-600 hover:border-slate-400 hover:bg-[#2a2a2a]",
                previewUrl ? "border-none p-0" : ""
              )}
            >
              {previewUrl ? (
                <div className="relative w-full h-[400px]">
                  <img src={previewUrl} alt="Preview" className="w-full h-full object-contain bg-black/50" />
                  <div className="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
                    <p className="text-white font-medium flex items-center gap-2">
                      <RefreshCw className="w-5 h-5" /> Change Image
                    </p>
                  </div>
                </div>
              ) : (
                <>
                  <div className="w-16 h-16 rounded-full bg-slate-800 flex items-center justify-center mb-4 group-hover:scale-110 transition-transform">
                    <UploadCloud className="w-8 h-8 text-slate-400 group-hover:text-red-400 transition-colors" />
                  </div>
                  <h3 className="text-xl font-semibold text-slate-200 mb-2">Drag & Drop Image</h3>
                  <p className="text-slate-400 text-sm max-w-xs">
                    or click to browse files. Supports JPG, JPEG, PNG up to 200MB.
                  </p>
                </>
              )}
              <input
                type="file"
                ref={fileInputRef}
                onChange={(e) => handleFileChange(e.target.files?.[0] || null)}
                accept="image/jpeg, image/jpg, image/png"
                className="hidden"
              />
            </div>

            <div className="flex justify-center gap-4 mt-6">
              <Button 
                onClick={() => fileInputRef.current?.click()} 
                variant="secondary" 
                size="lg"
                className="bg-slate-800 text-slate-200 hover:bg-slate-700 border-slate-700"
              >
                Browse files
              </Button>
              {file && (
                <Button 
                  onClick={handleReset} 
                  variant="outline" 
                  size="lg"
                  className="border-slate-700 text-slate-300 hover:bg-slate-800 hover:text-slate-100"
                >
                  Reset
                </Button>
              )}
            </div>
          </div>
        )}

        {/* Loading State */}
        {detectMutation.isPending && (
          <div className="flex flex-col items-center justify-center py-24 animate-in fade-in duration-300">
            <div className="relative w-20 h-20 mb-6">
              <div className="absolute inset-0 rounded-full border-4 border-slate-700"></div>
              <div className="absolute inset-0 rounded-full border-4 border-red-500 border-t-transparent animate-spin"></div>
              <div className="absolute inset-0 flex items-center justify-center">
                <PawPrint className="w-6 h-6 text-red-500 animate-pulse" />
              </div>
            </div>
            <h3 className="text-xl font-medium text-slate-200">Analyzing image...</h3>
            <p className="text-slate-400 mt-2">Identifying species across 6 taxonomic groups</p>
          </div>
        )}

        {/* Error State */}
        {detectMutation.isError && (
          <Alert variant="destructive" className="bg-red-950/50 border-red-900 text-red-200">
            <AlertCircle className="h-4 w-4" />
            <AlertTitle>Analysis Failed</AlertTitle>
            <AlertDescription>
              {detectMutation.error?.error || "We couldn't process this image. Please try another one."}
            </AlertDescription>
            <Button variant="outline" size="sm" onClick={handleReset} className="mt-4 border-red-800 bg-red-950 hover:bg-red-900">
              Try Again
            </Button>
          </Alert>
        )}

        {/* Results State */}
        {results && (
          <div className="space-y-6 animate-in slide-in-from-bottom-8 duration-700">
            
            {/* Header Actions & Summary */}
            <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 bg-[#222] p-6 rounded-xl border border-slate-800">
              <div>
                <h2 className="text-2xl font-bold text-white mb-2">Detection Results</h2>
                <p className="text-slate-300">{results.imageAnalysisSummary}</p>
                <div className="flex gap-4 mt-3 text-sm text-slate-500">
                  <span>Detected: <strong className="text-slate-200">{results.totalDetected}</strong></span>
                  <span>Processing time: <strong className="text-slate-200">{(results.processingTime / 1000).toFixed(2)}s</strong></span>
                </div>
              </div>
              <Button onClick={handleReset} className="bg-red-600 hover:bg-red-700 text-white shrink-0">
                Analyze Another Image
              </Button>
            </div>

            {/* Detections Grid */}
            <div className="grid grid-cols-1 gap-4">
              {results.detections.map((detection, i) => {
                const isHuman = detection.taxonomicGroup === "Human";
                return (
                  <Card 
                    key={i} 
                    className={cn(
                      "bg-[#222] border-slate-800 overflow-hidden",
                      "animate-in slide-in-from-bottom-4 fade-in duration-500 fill-mode-both"
                    )}
                    style={{ animationDelay: `${i * 100}ms` }}
                  >
                    <CardContent className="p-6">
                      <div className="flex flex-col md:flex-row gap-6">
                        
                        <div className="flex-1 space-y-4">
                          <div className="flex items-start justify-between">
                            <div>
                              <div className="flex items-center gap-3 mb-1">
                                <h3 className="text-xl font-bold text-slate-100">{detection.commonName}</h3>
                                <Badge variant="outline" className={cn("border bg-transparent", getTaxonomicColor(detection.taxonomicGroup))}>
                                  {detection.taxonomicGroup}
                                </Badge>
                              </div>
                              <p className="text-slate-400 italic font-serif text-sm">{detection.scientificName}</p>
                            </div>
                            
                            <div className="text-right">
                              <div className="text-2xl font-bold text-slate-200">{(detection.confidence * 100).toFixed(0)}%</div>
                              <div className="text-xs text-slate-500 uppercase tracking-wider font-semibold">Match</div>
                            </div>
                          </div>
                          
                          <Progress value={detection.confidence * 100} className="h-1.5 bg-slate-800" indicatorClassName={cn(isHuman ? "bg-slate-400" : "bg-red-500")} />

                          {detection.description && (
                            <p className="text-sm text-slate-300 leading-relaxed">
                              {detection.description}
                            </p>
                          )}
                          
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
                            {detection.habitat && (
                              <div>
                                <span className="block text-xs text-slate-500 uppercase tracking-wider font-semibold mb-1">Habitat</span>
                                <span className="text-sm text-slate-300">{detection.habitat}</span>
                              </div>
                            )}
                            {detection.conservationStatus && (
                              <div>
                                <span className="block text-xs text-slate-500 uppercase tracking-wider font-semibold mb-1">Conservation Status</span>
                                <span className="text-sm text-slate-300">{detection.conservationStatus}</span>
                              </div>
                            )}
                          </div>
                        </div>

                        {/* Status Badge Side */}
                        <div className="md:w-48 flex flex-col justify-center border-t md:border-t-0 md:border-l border-slate-800 pt-4 md:pt-0 md:pl-6">
                          <div className={cn(
                            "rounded-lg p-3 text-center border",
                            detection.ibisStatus === "found" 
                              ? "bg-emerald-950/30 border-emerald-900/50 text-emerald-400" 
                              : "bg-amber-950/30 border-amber-900/50 text-amber-400"
                          )}>
                            {detection.ibisStatus === "found" ? (
                              <CheckCircle2 className="w-6 h-6 mx-auto mb-2 opacity-80" />
                            ) : (
                              <XCircle className="w-6 h-6 mx-auto mb-2 opacity-80" />
                            )}
                            <div className="text-xs font-semibold uppercase tracking-wider">
                              {detection.ibisStatus === "found" ? "In IBIS Records" : "Not in IBIS Records"}
                            </div>
                          </div>
                        </div>

                      </div>
                    </CardContent>
                  </Card>
                )
              })}
            </div>

          </div>
        )}
      </div>
    </div>
  );
}
