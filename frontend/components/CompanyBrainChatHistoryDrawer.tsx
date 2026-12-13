"use client"

import { useState, useRef } from "react"
import { motion, AnimatePresence } from "framer-motion"
import { Plus, MessageSquare, Trash2, Edit2, Check } from "lucide-react"
import {
  renameChat,
  deleteChat,
  clearAllChats,
} from "@/lib/cosmos-chat"

interface Chat {
  id: string
  title: string
  timestamp: string
}

interface CompanyBrainChatHistoryDrawerProps {
  chats?: Chat[]
  userId: string
  onSelectChat: (chat: Chat) => void
  onChatsChanged?: () => void  // Optional callback to refresh chat list
}

export default function CompanyBrainChatHistoryDrawer({
  chats = [],
  userId,
  onSelectChat,
  onChatsChanged,
}: CompanyBrainChatHistoryDrawerProps) {
  const creatingNewRef = useRef(false)
  const [activeId, setActiveId] = useState<string | null>(null)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editingValue, setEditingValue] = useState("")

  const itemVariants = {
    initial: { opacity: 0, y: 3 },
    animate: { opacity: 1, y: 0 },
    exit: { opacity: 0, y: -3 },
  }

  const startRename = (chat: Chat) => {
    setEditingId(chat.id)
    setEditingValue(chat.title)
  }

  const finishRename = async (chatId: string) => {
    try {
      await renameChat(chatId, userId, editingValue.trim() || "Untitled Chat")
      onChatsChanged?.()
    } catch (err) {
      console.error("[CompanyBrainChatHistoryDrawer] rename failed:", err)
    }
    setEditingId(null)
  }

  const handleDelete = async (chatId: string) => {
    try {
      await deleteChat(chatId, userId)
      onChatsChanged?.()
    } catch (err) {
      console.error("[CompanyBrainChatHistoryDrawer] delete failed:", err)
    }
  }

  const handleClearAll = async () => {
    try {
      await clearAllChats(userId)
      onChatsChanged?.()
    } catch (err) {
      console.error("[CompanyBrainChatHistoryDrawer] clearAll failed:", err)
    }
  }

  return (
    <div className="flex w-full flex-col">

      {/* NEW CHAT */}
      <button
        onClick={() => {
          // Prevent rapid double-clicks creating multiple navigations
          if (creatingNewRef.current) return
          creatingNewRef.current = true
          console.log("[CompanyBrainChatHistoryDrawer] New Chat button clicked")
          onSelectChat({ id: "new", title: "New Chat", timestamp: "" })
          // Re-enable after a short debounce window; navigation will reset state
          setTimeout(() => {
            creatingNewRef.current = false
          }, 2000)
        }}
        className="w-full flex items-center gap-2 px-3 py-2 mb-3 rounded-md bg-[#2A8FBD] text-white font-medium text-sm hover:brightness-110 transition"
      >
        <Plus className="h-4 w-4" />
        New Chat
      </button>

      {/* CHAT LIST */}
      <div className="max-h-[45vh] overflow-y-auto pr-1 no-scrollbar">
        <AnimatePresence>
          {chats.map((chat) => (
            <motion.div
              key={chat.id}
              variants={itemVariants}
              initial="initial"
              animate="animate"
              exit="exit"
            >
              <div
                className={`group flex items-center justify-between px-3 py-2 rounded-md cursor-pointer transition ${activeId === chat.id
                    ? "bg-[#2A8FBD22] text-[#2A8FBD]"
                    : "hover:bg-gray-100 text-gray-800"
                  }`}
                onClick={() => {
                  setActiveId(chat.id)
                  onSelectChat(chat)
                }}
              >
                <div className="flex items-center gap-2 truncate">
                  <MessageSquare className="h-4 w-4 text-[#2A8FBD] group-hover:text-[#1b6f99]" />

                  {editingId === chat.id ? (
                    <input
                      autoFocus
                      value={editingValue}
                      onChange={(e) => setEditingValue(e.target.value)}
                      onKeyDown={(e) => e.key === "Enter" && finishRename(chat.id)}
                      className="text-sm px-1 py-0.5 rounded border border-gray-300 w-full"
                    />
                  ) : (
                    <span className="text-sm font-medium truncate">{chat.title}</span>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  {editingId === chat.id ? (
                    <Check
                      className="h-4 w-4 text-green-600 cursor-pointer"
                      onClick={(e) => {
                        e.stopPropagation()
                        finishRename(chat.id)
                      }}
                    />
                  ) : (
                    <Edit2
                      className="h-4 w-4 text-gray-300 opacity-0 group-hover:opacity-100 hover:text-[#2A8FBD] transition"
                      onClick={(e) => {
                        e.stopPropagation()
                        startRename(chat)
                      }}
                    />
                  )}

                  <Trash2
                    className="h-4 w-4 text-gray-300 opacity-0 group-hover:opacity-100 hover:text-red-500 transition"
                    onClick={async (e) => {
                      e.stopPropagation()
                      await handleDelete(chat.id)
                    }}
                  />
                </div>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>

      {/* CLEAR ALL */}
      <button
        onClick={handleClearAll}
        className="mt-4 w-full text-left text-xs text-gray-500 px-3 py-2 hover:text-[#2A8FBD] transition"
      >
        Clear chat history
      </button>
    </div>
  )
}
