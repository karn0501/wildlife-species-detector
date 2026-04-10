import { Router, type IRouter } from "express";
import multer from "multer";
import { openai } from "@workspace/integrations-openai-ai-server";
import { logger } from "../../lib/logger";

const router: IRouter = Router();

const upload = multer({
  storage: multer.memoryStorage(),
  limits: {
    fileSize: 200 * 1024 * 1024,
  },
  fileFilter: (_req, file, cb) => {
    const allowed = ["image/jpeg", "image/jpg", "image/png", "image/webp"];
    if (allowed.includes(file.mimetype)) {
      cb(null, true);
    } else {
      cb(new Error("Only JPEG, JPG, PNG, and WebP images are allowed"));
    }
  },
});

const SYSTEM_PROMPT = `You are an expert wildlife taxonomist and ecologist specializing in the fauna of the Indian subcontinent. You analyze images and identify all species visible in the image.

Your task is to detect and classify ALL animals/organisms visible in the image into one of these taxonomic groups recognized by the IBIS (Indian Biodiversity Information System) portal:
- Mammal
- Reptile
- Insect
- Bird
- Amphibian
- Arachnid

Special cases:
- If the image contains a human being, classify them as taxonomicGroup: "Human" with scientificName: "Homo sapiens" and commonName: "Human"
- If you detect something that is NOT an animal from the above groups (e.g., plants, fungi, landscapes, objects, etc.) or cannot identify the species, set ibisStatus: "not_in_record" and taxonomicGroup: "Unknown"

For each detected entity, provide:
1. Common name in English
2. Scientific name (binomial nomenclature)
3. Taxonomic group
4. Confidence level (0.0 to 1.0)
5. IBIS portal status: "found" if it's a species found in the Indian subcontinent that would appear in IBIS, "not_in_record" otherwise
6. Brief description (1-2 sentences about the species)
7. Typical habitat in the Indian subcontinent
8. IUCN conservation status (LC, NT, VU, EN, CR, EW, EX, or null if unknown)

IMPORTANT RULES:
- Only identify species that are genuinely visible and identifiable in the image
- For humans: always use taxonomicGroup: "Human", scientificName: "Homo sapiens", ibisStatus: "not_in_record"
- For non-animal or unrecognizable subjects: set ibisStatus: "not_in_record", taxonomicGroup: "Unknown"
- Be scientifically accurate - if you're uncertain, lower the confidence score
- Focus on Indian subcontinent species for IBIS records (India, Pakistan, Bangladesh, Nepal, Sri Lanka, Bhutan, Myanmar)
- If a species exists in India/South Asia, set ibisStatus: "found", otherwise "not_in_record"

Respond ONLY with a valid JSON object in this exact format:
{
  "detections": [
    {
      "commonName": "string",
      "scientificName": "string",
      "taxonomicGroup": "Mammal|Reptile|Insect|Bird|Amphibian|Arachnid|Human|Unknown",
      "confidence": 0.0-1.0,
      "ibisStatus": "found|not_in_record",
      "description": "string or null",
      "habitat": "string or null",
      "conservationStatus": "string or null"
    }
  ],
  "imageAnalysisSummary": "string describing what was found in the image overall"
}`;

router.post(
  "/species/detect",
  upload.single("image"),
  async (req, res): Promise<void> => {
    const startTime = Date.now();

    if (!req.file) {
      res.status(400).json({ error: "No image file provided" });
      return;
    }

    const imageBase64 = req.file.buffer.toString("base64");
    const mimeType = req.file.mimetype;

    req.log.info({ fileSize: req.file.size, mimeType }, "Processing image for species detection");

    const response = await openai.chat.completions.create({
      model: "gpt-5.2",
      max_completion_tokens: 4096,
      messages: [
        {
          role: "system",
          content: SYSTEM_PROMPT,
        },
        {
          role: "user",
          content: [
            {
              type: "image_url",
              image_url: {
                url: `data:${mimeType};base64,${imageBase64}`,
                detail: "high",
              },
            },
            {
              type: "text",
              text: "Please analyze this image and identify all species/organisms visible. Return the results as a JSON object following the exact format specified.",
            },
          ],
        },
      ],
    });

    const content = response.choices[0]?.message?.content;
    if (!content) {
      req.log.error("No response content from OpenAI");
      res.status(500).json({ error: "Failed to analyze image" });
      return;
    }

    let parsed: {
      detections: Array<{
        commonName: string;
        scientificName: string;
        taxonomicGroup: string;
        confidence: number;
        ibisStatus: string;
        description: string | null;
        habitat: string | null;
        conservationStatus: string | null;
      }>;
      imageAnalysisSummary: string;
    };

    try {
      const jsonMatch = content.match(/\{[\s\S]*\}/);
      if (!jsonMatch) {
        throw new Error("No JSON found in response");
      }
      parsed = JSON.parse(jsonMatch[0]);
    } catch (err) {
      req.log.error({ err, content }, "Failed to parse OpenAI response as JSON");
      res.status(500).json({ error: "Failed to parse species detection results" });
      return;
    }

    const processingTime = Date.now() - startTime;

    req.log.info(
      { detectionCount: parsed.detections.length, processingTime },
      "Species detection completed"
    );

    res.json({
      detections: parsed.detections,
      totalDetected: parsed.detections.length,
      imageAnalysisSummary: parsed.imageAnalysisSummary,
      processingTime,
    });
  }
);

export default router;
