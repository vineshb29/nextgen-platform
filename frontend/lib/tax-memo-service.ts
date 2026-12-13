/**
 * Tax Memo Generation Service
 * Frontend service for generating tax memoranda from conversations
 */

import { API_ENDPOINTS } from './api-config'

const API_BASE_URL = API_ENDPOINTS.TAX_MEMO_GENERATE.replace('/tax-memo/generate', '')

export interface TaxMemoRequest {
  conversation_history: Array<{
    role: string
    content: string
  }>
  memo_prompt?: string
  client_name?: string
  subject_line?: string
  focus_jurisdictions?: string[]
  focus_tax_types?: string[]
  context_json?: string
  attachments_text?: string
  include_chat_context?: boolean
  include_attachments?: boolean
  force_regulatory_index?: boolean
  preparer_name?: string
  format?: 'docx' | 'markdown'
}

export interface TaxMemoResponse {
  success: boolean
  memo_content?: string
  metadata?: {
    generated_date?: string
    recipient?: string
    subject?: string
    memo_date?: string
  }
  error?: string
}

/**
 * Generate a tax memo from conversation history
 */
export async function generateTaxMemo(
  request: TaxMemoRequest
): Promise<TaxMemoResponse> {
  try {
    const response = await fetch(`${API_BASE_URL}/tax-memo/generate`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(request),
    })

    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}))
      throw new Error(errorData.detail || `HTTP error! status: ${response.status}`)
    }

    // Check if response is a Word document or JSON
    const contentType = response.headers.get('content-type') || ''
    
    if (contentType.includes('application/vnd.openxmlformats-officedocument.wordprocessingml.document')) {
      // It's a Word document - download it
      const blob = await response.blob()
      const contentDisposition = response.headers.get('content-disposition') || ''
      const filenameMatch = contentDisposition.match(/filename="(.+)"/)
      const filename = filenameMatch ? filenameMatch[1] : `Tax_Memo_${new Date().toISOString().split('T')[0]}.docx`
      
      // Trigger download
      const url = window.URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = filename
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
      window.URL.revokeObjectURL(url)
      
      return {
        success: true,
        memo_content: '(Word document downloaded)',
      }
    }
    
    // Otherwise parse as JSON
    const data = await response.json()
    return data
  } catch (error) {
    console.error('Error generating tax memo:', error)
    return {
      success: false,
      error: error instanceof Error ? error.message : 'Unknown error occurred',
    }
  }
}

/**
 * Extract client name from conversation history
 */
export function extractClientNameFromConversation(
  messages: Array<{ role: string; content: string }>
): string {
  // Simple extraction - looks for entity names (BV, GmbH, Inc, etc.)
  for (const msg of messages) {
    const content = msg.content
    
    // Look for common entity suffixes
    const patterns = [
      /([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+(BV|GmbH|Inc|Ltd|LLC|SA|AG|NV)/g,
      /([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+(?:company|corporation|entity)/gi,
    ]
    
    for (const pattern of patterns) {
      const match = pattern.exec(content)
      if (match) {
        return match[0]
      }
    }
  }
  
  return 'Client'
}

/**
 * Extract subject line from conversation
 */
export function extractSubjectFromConversation(
  messages: Array<{ role: string; content: string }>
): string {
  const content = messages.map(m => m.content.toLowerCase()).join(' ')
  
  // Tax topic detection
  if (content.includes('dividend') || content.includes('withholding')) {
    return 'Dividend Withholding Tax Analysis'
  } else if (content.includes('transfer pricing') || content.includes('tp ')) {
    return 'Transfer Pricing Documentation'
  } else if (content.includes('vat') || content.includes('gst')) {
    return 'VAT Registration and Compliance'
  } else if (content.includes('corporate tax') || content.includes('cit')) {
    return 'Corporate Income Tax Analysis'
  } else if (content.includes('pillar two') || content.includes('pillar 2')) {
    return 'Pillar Two / QDMTT Analysis'
  }
  
  return 'Tax Analysis and Recommendations'
}

/**
 * Extract jurisdictions from conversation
 */
export function extractJurisdictionsFromConversation(
  messages: Array<{ role: string; content: string }>
): string[] {
  const content = messages.map(m => m.content.toLowerCase()).join(' ')
  const jurisdictions: string[] = []
  
  const countryMap: Record<string, string[]> = {
    'Netherlands': ['netherlands', 'dutch', ' nl ', 'holland'],
    'Germany': ['germany', 'german', ' de ', 'deutschland'],
    'United Kingdom': ['uk', 'united kingdom', 'british', 'britain', 'england'],
    'United States': ['usa', 'us', 'united states', 'american', 'america'],
    'France': ['france', 'french', ' fr '],
    'Belgium': ['belgium', 'belgian', ' be '],
    'Luxembourg': ['luxembourg', 'luxembourgish', ' lu '],
    'Switzerland': ['switzerland', 'swiss', ' ch '],
    'Ireland': ['ireland', 'irish', ' ie '],
    'Spain': ['spain', 'spanish', ' es '],
    'Italy': ['italy', 'italian', ' it '],
  }
  
  for (const [country, keywords] of Object.entries(countryMap)) {
    if (keywords.some(keyword => content.includes(keyword))) {
      if (!jurisdictions.includes(country)) {
        jurisdictions.push(country)
      }
    }
  }
  
  return jurisdictions
}

/**
 * Download memo as markdown file
 */
export function downloadMemoAsFile(
  memoContent: string,
  clientName: string = 'Client'
): void {
  const blob = new Blob([memoContent], { type: 'text/markdown' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  const filename = `Tax_Memo_${clientName.replace(/\s+/g, '_')}_${new Date().toISOString().split('T')[0]}.md`
  
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}
