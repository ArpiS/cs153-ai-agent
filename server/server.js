import express from 'express';
import dotenv from 'dotenv';
import fetch from 'node-fetch';
import cors from 'cors';

dotenv.config();

const app = express();
const port = 3001;

// Middleware to set CSP headers
app.use((req, res, next) => {
  res.setHeader("Content-Security-Policy", "connect-src 'self' http://localhost:3001; default-src 'self'");
  next();
});

// Using the cors middleware to handle CORS issues
const corsOptions = {
  origin: 'https://propecia-caps-links-symposium.trycloudflare.com', // Replace with your specific origin
  optionsSuccessStatus: 200 // Some legacy browsers (IE11, various SmartTVs) choke on 204
};
app.use(cors(corsOptions));

app.use(express.json());

app.post("/chat", async (req, res) => {
  const { query } = req.body;
  if (!query) {
    return res.status(400).json({ error: "No query provided" });
  }

  try {
    const response = await fetch("http://localhost:5000/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });

    if (response.ok) {
      const data = await response.json();
      res.json(data);
    } else {
      const errorText = await response.text();
      res.status(response.status).json({ error: "Failed to fetch Mistral response.", details: errorText });
    }
  } catch (error) {
    res.status(500).json({ error: "Failed to communicate with Mistral server.", details: error.message });
  }
});

app.post("/construct_igv", async (req, res) => {
  const { visualization_description } = req.body;

  if (!visualization_description) {
    return res.status(400).json({ error: "No visualization description provided" });
  }

  try {
    const response = await fetch("http://localhost:5000/construct_igv", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ visualization_description }),
    });

    if (response.ok) {
      const data = await response.json();
      res.json(data);
    } else {
      const errorText = await response.text();
      res.status(response.status).json({ error: "Failed to construct IGV.", details: errorText });
    }
  } catch (error) {
    res.status(500).json({ error: "Failed to communicate with IGV constructor.", details: error.message });
  }
});

app.listen(port, () => {
  console.log(`Server listening at http://localhost:${port}`);
});