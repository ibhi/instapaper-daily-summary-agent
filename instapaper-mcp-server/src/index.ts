#!/usr/bin/env node

import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { SSEServerTransport } from '@modelcontextprotocol/sdk/server/sse.js';
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
  ListResourcesRequestSchema,
  ReadResourceRequestSchema,
  ListPromptsRequestSchema,
  GetPromptRequestSchema,
} from '@modelcontextprotocol/sdk/types.js';
import { InstapaperClient } from './instapaper-client.js';
import * as dotenv from 'dotenv';
import express from 'express';
import cors from 'cors';

// Load environment variables
dotenv.config();

// Validate required environment variables
const requiredEnvVars = [
  'INSTAPAPER_CONSUMER_KEY',
  'INSTAPAPER_CONSUMER_SECRET',
  'INSTAPAPER_USERNAME',
  'INSTAPAPER_PASSWORD',
];

for (const envVar of requiredEnvVars) {
  if (!process.env[envVar]) {
    throw new Error(`Missing required environment variable: ${envVar}`);
  }
}

// Initialize Instapaper client
const client = new InstapaperClient({
  consumerKey: process.env.INSTAPAPER_CONSUMER_KEY!,
  consumerSecret: process.env.INSTAPAPER_CONSUMER_SECRET!,
  username: process.env.INSTAPAPER_USERNAME!,
  password: process.env.INSTAPAPER_PASSWORD!,
});

// Create MCP server
const server = new Server(
  {
    name: 'instapaper-mcp-server',
    version: '1.0.0',
  },
  {
    capabilities: {
      tools: {},
      resources: {},
      prompts: {},
    },
  }
);

const app = express();
app.use(cors());

let transport: SSEServerTransport | null = null;

app.get('/sse', async (req, res) => {
  console.log('Received SSE connection request');
  transport = new SSEServerTransport('/messages', res);
  await server.connect(transport);
});

app.post('/messages', async (req, res) => {
  console.log('Received POST message', req.url, req.query);
  if (transport) {
    try {
      await transport.handlePostMessage(req, res);
    } catch (err) {
      console.error('Error handling POST message:', err);
      // Try to send error if not headers sent
      if (!res.headersSent) {
        res.status(500).json({ error: String(err) });
      }
    }
  } else {
    console.error('No active transport for POST message');
    res.status(500).send('No active transport');
  }
});

const PORT = process.env.PORT || 3000;

client.authenticate().then(() => {
  console.log('Successfully authenticated with Instapaper');
  app.listen(PORT, () => {
    console.log(`Instapaper MCP Server running on port ${PORT}`);
  });
}).catch(err => {
  console.error('Failed to authenticate with Instapaper:', err);
  process.exit(1);
});

/**
 * TOOLS - Actions Claude can take
 * Organized by frequency of use for optimal LLM discovery
 */
server.setRequestHandler(ListToolsRequestSchema, async () => {
  return {
    tools: [
      // ========== DISCOVERY & READING (Read-Only) ==========
      {
        name: 'list_bookmarks',
        description: 'List bookmarks from a specific folder or search results. Retrieve unread, archived, or starred articles with optional limit. This is the primary way to browse your reading list. Supports filtering by folder, limit, and sync parameters for efficient bulk data retrieval.',
        inputSchema: {
          type: 'object',
          properties: {
            folder: {
              type: 'string',
              description: 'Folder to list from: "unread" (default), "archive", "starred", or a folder_id',
            },
            limit: {
              type: 'number',
              description: 'Maximum number of bookmarks to return (1-500, default 25)',
              minimum: 1,
              maximum: 500,
            },
            have: {
              type: 'string',
              description: 'Optional: comma-separated bookmark IDs you already have for sync optimization',
            },
          },
          required: [],
        },
      },
      {
        name: 'search_bookmarks',
        description: 'Find bookmarks by searching through titles, URLs, and descriptions. Supports optional filtering by folder (use "unread", "archive", "starred", or a specific folder_id) and result limits. Useful for discovering articles on specific topics or finding previously saved content.',
        inputSchema: {
          type: 'object',
          properties: {
            query: {
              type: 'string',
              description: 'Search query',
            },
            folder: {
              type: 'string',
              description: 'Optional folder to search in (unread, archive, starred, or folder_id)',
            },
            limit: {
              type: 'number',
              description: 'Maximum number of results (default 25)',
              default: 25,
            },
          },
          required: ['query'],
        },
      },
      {
        name: 'get_article_content',
        description: 'Retrieve the complete text content of a single article. Use this to analyze, summarize, or process the full article text. Requires a bookmark ID. Returns the article as plain text.',
        inputSchema: {
          type: 'object',
          properties: {
            bookmark_id: {
              type: 'number',
              description: 'ID of the bookmark to fetch content for',
            },
          },
          required: ['bookmark_id'],
        },
      },
      {
        name: 'get_articles_content_bulk',
        description: 'Fetch the complete text of multiple articles simultaneously for efficient bulk analysis. Provide an array of bookmark IDs. Articles are retrieved in parallel for best performance. Each article is returned with its ID, content, or error status. Ideal for synthesizing information across multiple sources, comparing perspectives, or comprehensive research analysis.',
        inputSchema: {
          type: 'object',
          properties: {
            bookmark_ids: {
              type: 'array',
              items: {
                type: 'number',
              },
              description: 'Array of bookmark IDs to fetch content for',
            },
          },
          required: ['bookmark_ids'],
        },
      },
      {
        name: 'list_highlights',
        description: 'Retrieve all highlights/excerpts saved from a specific article. Shows all the important passages you have highlighted in that bookmark, useful for reviewing key points and important takeaways.',
        inputSchema: {
          type: 'object',
          properties: {
            bookmark_id: {
              type: 'number',
              description: 'ID of the bookmark',
            },
          },
          required: ['bookmark_id'],
        },
      },

      // ========== FOLDER MANAGEMENT (Read-Only) ==========
      {
        name: 'list_folders',
        description: 'Retrieve all folders in your Instapaper account. This shows custom folders you have created for organizing articles. Returns folder names, IDs, and positions.',
        inputSchema: {
          type: 'object',
          properties: {},
        },
      },
    ],
  };
});

server.setRequestHandler(CallToolRequestSchema, async (request) => {
  try {
    const { name, arguments: args } = request.params;
    const typedArgs = args as Record<string, unknown>;

    switch (name) {
      case 'list_bookmarks': {
        const bookmarks = await client.listBookmarks({
          folder: typedArgs.folder as string | undefined,
          limit: (typedArgs.limit as number) || 25,
          have: typedArgs.have as string | undefined,
        });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  total: bookmarks.length,
                  bookmarks,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'add_bookmark': {
        const bookmark = await client.addBookmark(typedArgs.url as string, {
          title: typedArgs.title as string | undefined,
          description: typedArgs.description as string | undefined,
          folder_id: typedArgs.folder_id as number | undefined,
        });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                bookmark_id: bookmark.bookmark_id,
                title: bookmark.title,
                url: bookmark.url,
              }, null, 2),
            },
          ],
        };
      }

      case 'add_private_bookmark': {
        const bookmark = await client.addPrivateBookmark(typedArgs.content as string, {
          title: typedArgs.title as string | undefined,
          description: typedArgs.description as string | undefined,
          source_label: typedArgs.source_label as string,
          folder_id: typedArgs.folder_id as number | undefined,
        });
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({
                success: true,
                bookmark_id: bookmark.bookmark_id,
                title: bookmark.title,
                private_source: bookmark.private_source,
                message: 'Private bookmark saved successfully',
              }, null, 2),
            },
          ],
        };
      }

      case 'delete_bookmark': {
        await client.deleteBookmark(typedArgs.bookmark_id as number);
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, message: 'Bookmark deleted' }),
            },
          ],
        };
      }

      case 'archive_bookmark': {
        const bookmark = await client.archiveBookmark(typedArgs.bookmark_id as number);
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, bookmark }, null, 2),
            },
          ],
        };
      }

      case 'unarchive_bookmark': {
        const bookmark = await client.unarchiveBookmark(typedArgs.bookmark_id as number);
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, bookmark }, null, 2),
            },
          ],
        };
      }

      case 'star_bookmark': {
        const bookmark = await client.starBookmark(typedArgs.bookmark_id as number);
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, bookmark }, null, 2),
            },
          ],
        };
      }

      case 'unstar_bookmark': {
        const bookmark = await client.unstarBookmark(typedArgs.bookmark_id as number);
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, bookmark }, null, 2),
            },
          ],
        };
      }

      case 'move_bookmark': {
        const bookmark = await client.moveBookmark(typedArgs.bookmark_id as number, typedArgs.folder_id as number);
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, bookmark }, null, 2),
            },
          ],
        };
      }

      case 'move_bookmarks_bulk': {
        const bookmarkIds = typedArgs.bookmark_ids as number[];
        const folderId = typedArgs.folder_id as number;
        const results: Record<number, { success: boolean } | { error: string }> = {};

        // Move bookmarks in parallel
        const promises = bookmarkIds.map(async (id) => {
          try {
            await client.moveBookmark(id, folderId);
            results[id] = { success: true };
          } catch (error) {
            results[id] = {
              error: error instanceof Error ? error.message : 'Unknown error',
            };
          }
        });

        await Promise.all(promises);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  total: bookmarkIds.length,
                  moved: Object.values(results).filter((r) => 'success' in r).length,
                  failed: Object.values(results).filter((r) => 'error' in r).length,
                  folder_id: folderId,
                  results,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'star_bookmarks_bulk': {
        const bookmarkIds = typedArgs.bookmark_ids as number[];
        const results: Record<number, { success: boolean } | { error: string }> = {};

        // Star bookmarks in parallel
        const promises = bookmarkIds.map(async (id) => {
          try {
            await client.starBookmark(id);
            results[id] = { success: true };
          } catch (error) {
            results[id] = {
              error: error instanceof Error ? error.message : 'Unknown error',
            };
          }
        });

        await Promise.all(promises);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  total: bookmarkIds.length,
                  starred: Object.values(results).filter((r) => 'success' in r).length,
                  failed: Object.values(results).filter((r) => 'error' in r).length,
                  results,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'unstar_bookmarks_bulk': {
        const bookmarkIds = typedArgs.bookmark_ids as number[];
        const results: Record<number, { success: boolean } | { error: string }> = {};

        // Unstar bookmarks in parallel
        const promises = bookmarkIds.map(async (id) => {
          try {
            await client.unstarBookmark(id);
            results[id] = { success: true };
          } catch (error) {
            results[id] = {
              error: error instanceof Error ? error.message : 'Unknown error',
            };
          }
        });

        await Promise.all(promises);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  total: bookmarkIds.length,
                  unstarred: Object.values(results).filter((r) => 'success' in r).length,
                  failed: Object.values(results).filter((r) => 'error' in r).length,
                  results,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'archive_bookmarks_bulk': {
        const bookmarkIds = typedArgs.bookmark_ids as number[];
        const results: Record<number, { success: boolean } | { error: string }> = {};

        // Archive bookmarks in parallel
        const promises = bookmarkIds.map(async (id) => {
          try {
            await client.archiveBookmark(id);
            results[id] = { success: true };
          } catch (error) {
            results[id] = {
              error: error instanceof Error ? error.message : 'Unknown error',
            };
          }
        });

        await Promise.all(promises);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  total: bookmarkIds.length,
                  archived: Object.values(results).filter((r) => 'success' in r).length,
                  failed: Object.values(results).filter((r) => 'error' in r).length,
                  results,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'unarchive_bookmarks_bulk': {
        const bookmarkIds = typedArgs.bookmark_ids as number[];
        const results: Record<number, { success: boolean } | { error: string }> = {};

        // Unarchive bookmarks in parallel
        const promises = bookmarkIds.map(async (id) => {
          try {
            await client.unarchiveBookmark(id);
            results[id] = { success: true };
          } catch (error) {
            results[id] = {
              error: error instanceof Error ? error.message : 'Unknown error',
            };
          }
        });

        await Promise.all(promises);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  total: bookmarkIds.length,
                  unarchived: Object.values(results).filter((r) => 'success' in r).length,
                  failed: Object.values(results).filter((r) => 'error' in r).length,
                  results,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'update_read_progress_bulk': {
        const bookmarkIds = typedArgs.bookmark_ids as number[];
        const progress = typedArgs.progress as number;
        const results: Record<number, { success: boolean } | { error: string }> = {};

        // Update progress for bookmarks in parallel
        const promises = bookmarkIds.map(async (id) => {
          try {
            await client.updateReadProgress(id, progress);
            results[id] = { success: true };
          } catch (error) {
            results[id] = {
              error: error instanceof Error ? error.message : 'Unknown error',
            };
          }
        });

        await Promise.all(promises);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  total: bookmarkIds.length,
                  updated: Object.values(results).filter((r) => 'success' in r).length,
                  failed: Object.values(results).filter((r) => 'error' in r).length,
                  progress,
                  results,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'update_read_progress': {
        const bookmark = await client.updateReadProgress(typedArgs.bookmark_id as number, typedArgs.progress as number);
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, progress: typedArgs.progress }, null, 2),
            },
          ],
        };
      }

      case 'list_folders': {
        const folders = await client.listFolders();
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ folders }, null, 2),
            },
          ],
        };
      }

      case 'create_folder': {
        const folder = await client.addFolder(typedArgs.title as string);
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, folder }, null, 2),
            },
          ],
        };
      }

      case 'delete_folder': {
        await client.deleteFolder(typedArgs.folder_id as number);
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, message: 'Folder deleted' }),
            },
          ],
        };
      }

      case 'reorder_folders': {
        const folderOrder = typedArgs.folder_order as Array<{ folder_id: number; position: number }>;
        const folders = await client.reorderFolders(folderOrder);
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, folders }, null, 2),
            },
          ],
        };
      }

      case 'add_highlight': {
        const highlight = await client.addHighlight(
          typedArgs.bookmark_id as number,
          typedArgs.text as string,
          typedArgs.position as number
        );
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, highlight }, null, 2),
            },
          ],
        };
      }

      case 'list_highlights': {
        const highlights = await client.listHighlights(typedArgs.bookmark_id as number);
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ highlights }, null, 2),
            },
          ],
        };
      }

      case 'delete_highlight': {
        await client.deleteHighlight(typedArgs.highlight_id as number);
        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify({ success: true, message: 'Highlight deleted' }),
            },
          ],
        };
      }

      case 'search_bookmarks': {
        const bookmarks = await client.listBookmarks({
          folder: typedArgs.folder as string | undefined,
          limit: (typedArgs.limit as number) || 25,
        });

        // Simple client-side search (Instapaper API doesn't have built-in search)
        const query = (typedArgs.query as string).toLowerCase();
        const filtered = bookmarks.filter(
          (b) =>
            b.title.toLowerCase().includes(query) ||
            b.url.toLowerCase().includes(query) ||
            (b.description && b.description.toLowerCase().includes(query))
        );

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  query: typedArgs.query,
                  results: filtered.length,
                  bookmarks: filtered,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'get_article_content': {
        const content = await client.getArticleText(typedArgs.bookmark_id as number);
        return {
          content: [
            {
              type: 'text',
              text: content,
            },
          ],
        };
      }

      case 'get_articles_content_bulk': {
        const bookmarkIds = typedArgs.bookmark_ids as number[];
        const results: Record<number, { content: string } | { error: string }> = {};

        // Fetch articles in parallel for better performance
        const promises = bookmarkIds.map(async (id) => {
          try {
            const content = await client.getArticleText(id);
            results[id] = { content };
          } catch (error) {
            results[id] = {
              error: error instanceof Error ? error.message : 'Unknown error',
            };
          }
        });

        await Promise.all(promises);

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  total: bookmarkIds.length,
                  fetched: Object.values(results).filter((r) => 'content' in r).length,
                  failed: Object.values(results).filter((r) => 'error' in r).length,
                  articles: results,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      default:
        throw new Error(`Unknown tool: ${name}`);
    }
  } catch (error) {
    return {
      content: [
        {
          type: 'text',
          text: JSON.stringify({
            error: error instanceof Error ? error.message : 'Unknown error',
          }),
        },
      ],
      isError: true,
    };
  }
});

/**
 * RESOURCES - Data Claude can read
 */
server.setRequestHandler(ListResourcesRequestSchema, async () => {
  return {
    resources: [
      {
        uri: 'instapaper://bookmarks/unread',
        name: 'Unread Bookmarks',
        description: 'All unread articles in your Instapaper account',
        mimeType: 'application/json',
      },
      {
        uri: 'instapaper://bookmarks/archive',
        name: 'Archived Bookmarks',
        description: 'All archived articles',
        mimeType: 'application/json',
      },
      {
        uri: 'instapaper://bookmarks/starred',
        name: 'Starred Bookmarks',
        description: 'All starred articles',
        mimeType: 'application/json',
      },
      {
        uri: 'instapaper://folders',
        name: 'Folders',
        description: 'List of all folders',
        mimeType: 'application/json',
      },
    ],
  };
});

server.setRequestHandler(ReadResourceRequestSchema, async (request) => {
  try {
    const uri = request.params.uri.toString();

    if (uri === 'instapaper://bookmarks/unread') {
      const bookmarks = await client.listBookmarks({ folder: 'unread' });
      return {
        contents: [
          {
            uri,
            mimeType: 'application/json',
            text: JSON.stringify(bookmarks, null, 2),
          },
        ],
      };
    }

    if (uri === 'instapaper://bookmarks/archive') {
      const bookmarks = await client.listBookmarks({ folder: 'archive' });
      return {
        contents: [
          {
            uri,
            mimeType: 'application/json',
            text: JSON.stringify(bookmarks, null, 2),
          },
        ],
      };
    }

    if (uri === 'instapaper://bookmarks/starred') {
      const bookmarks = await client.listBookmarks({ folder: 'starred' });
      return {
        contents: [
          {
            uri,
            mimeType: 'application/json',
            text: JSON.stringify(bookmarks, null, 2),
          },
        ],
      };
    }

    if (uri === 'instapaper://folders') {
      const folders = await client.listFolders();
      return {
        contents: [
          {
            uri,
            mimeType: 'application/json',
            text: JSON.stringify(folders, null, 2),
          },
        ],
      };
    }

    // Handle folder-specific resources: instapaper://folder/{folder_id}
    if (uri.startsWith('instapaper://folder/')) {
      const folderId = uri.split('/').pop();
      const bookmarks = await client.listBookmarks({ folder: folderId });
      return {
        contents: [
          {
            uri,
            mimeType: 'application/json',
            text: JSON.stringify(bookmarks, null, 2),
          },
        ],
      };
    }

    // Handle article text: instapaper://article/{bookmark_id}
    if (uri.startsWith('instapaper://article/')) {
      const bookmarkId = parseInt(uri.split('/').pop() || '0', 10);
      const text = await client.getArticleText(bookmarkId);
      return {
        contents: [
          {
            uri,
            mimeType: 'text/plain',
            text,
          },
        ],
      };
    }

    throw new Error(`Unknown resource URI: ${uri}`);
  } catch (error) {
    throw new Error(`Failed to read resource: ${error instanceof Error ? error.message : 'Unknown error'}`);
  }
});

/**
 * PROMPTS - Reusable workflows
 */
server.setRequestHandler(ListPromptsRequestSchema, async () => {
  return {
    prompts: [
      {
        name: 'weekly_reading_digest',
        description: 'Generate a weekly digest of unread articles organized by topic',
      },
      {
        name: 'recommend_next_read',
        description: 'Suggest which article to read next based on interests and starred content',
      },
      {
        name: 'research_synthesis',
        description: 'Synthesize insights from articles on a specific topic',
        arguments: [
          {
            name: 'topic',
            description: 'The research topic to synthesize',
            required: true,
          },
        ],
      },
      {
        name: 'organize_backlog',
        description: 'Suggest how to organize unread articles into folders',
      },
      {
        name: 'archive_candidates',
        description: 'Identify old unread articles that might be worth archiving',
      },
      {
        name: 'save_as_private_bookmark',
        description: 'Guidelines for saving content to private bookmarks (emails, notes, clipped text, etc.)',
      },
    ],
  };
});

server.setRequestHandler(GetPromptRequestSchema, async (request) => {
  const { name, arguments: args } = request.params;
  const typedArgs = args as Record<string, unknown> | undefined;

  switch (name) {
    case 'weekly_reading_digest':
      return {
        messages: [
          {
            role: 'user',
            content: {
              type: 'text',
              text: 'Please analyze my unread Instapaper articles and create a weekly reading digest. Group articles by topic, highlight the most important ones, and suggest a reading order.',
            },
          },
        ],
      };

    case 'recommend_next_read':
      return {
        messages: [
          {
            role: 'user',
            content: {
              type: 'text',
              text: 'Based on my starred articles and reading history, recommend which unread article I should read next and explain why it would be valuable.',
            },
          },
        ],
      };

    case 'research_synthesis':
      if (!typedArgs?.topic) {
        throw new Error('Topic argument is required');
      }
      return {
        messages: [
          {
            role: 'user',
            content: {
              type: 'text',
              text: `Please find all articles in my Instapaper related to "${typedArgs.topic}" and provide a comprehensive synthesis of the key insights, themes, and practical takeaways.`,
            },
          },
        ],
      };

    case 'organize_backlog':
      return {
        messages: [
          {
            role: 'user',
            content: {
              type: 'text',
              text: 'Review my unread articles and suggest a folder organization system. Propose folder names and which articles should go in each folder.',
            },
          },
        ],
      };

    case 'archive_candidates':
      return {
        messages: [
          {
            role: 'user',
            content: {
              type: 'text',
              text: 'Identify unread articles that are older than 3 months or seem less relevant now. Suggest which ones to archive and which to keep.',
            },
          },
        ],
      };

    case 'save_as_private_bookmark':
      return {
        messages: [
          {
            role: 'user',
            content: {
              type: 'text',
              text: `You have access to the add_private_bookmark tool for saving content from LLMs and generated text to Instapaper.

WHEN TO USE add_private_bookmark:
- Saving AI-generated content (summaries, analyses, notes you create)
- Saving email subscriptions or newsletters (source: "email")
- Saving personal notes or research (source: "notebook")
- Saving Slack messages or team communications (source: "slack")
- Saving clipped text or snippets (source: "clipped-text")
- Saving any URL-less content you want to preserve

WHEN TO USE add_bookmark instead:
- Saving web articles or web pages (these have URLs)
- Saving content from websites
- Saving any content where you have an HTTP/HTTPS URL

KEY DIFFERENCES:
- add_bookmark: Requires a URL, for web content
- add_private_bookmark: No URL needed, for personal/generated content

BEST PRACTICES FOR LLM-GENERATED CONTENT:
1. When you create a summary, analysis, or generated text: Use add_private_bookmark to save it
2. Set source_label to something descriptive like "generated", "summary", "notes", "analysis"
3. Include a meaningful title that describes what was generated
4. Add a description explaining the context
5. This creates an archived record of your AI interactions

EXAMPLE USAGE:
If you've generated a research summary, save it with:
  - content: The full generated text/HTML
  - title: "Research Summary: [Topic]"
  - source_label: "generated" or "analysis"
  - description: "Generated by AI on [date] for [purpose]"

This helps you maintain a searchable archive of all your generated insights and analyses.`,
            },
          },
        ],
      };

    default:
      throw new Error(`Unknown prompt: ${name}`);
  }
});

/**
 * Start the server
 */
// Main execution handled by Express server startup

