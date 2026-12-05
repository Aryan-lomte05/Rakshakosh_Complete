"""
Context Builder - Enhanced for World-Class Answer Quality
Prioritizes matched chunks and adds clear section markers.
"""

class ContextBuilder:

    def build(self, chunks):
        """
        Build context with matched chunks first, clearly marked.
        """
        context_blocks = []
        citations = []
        
        # Separate matched vs neighbor chunks
        matched_chunks = [c for c in chunks if c.get("is_matched", False)]
        neighbor_chunks = [c for c in chunks if not c.get("is_matched", False)]
        
        # Add matched chunks first with clear marker
        if matched_chunks:
            context_blocks.append("=== MOST RELEVANT PASSAGES ===")
            for c in matched_chunks:
                content = c.get("parent_text") or c.get("text", "")
                block = f"[{c['doc_name']} | Page {c['page_start']}]\n{content}"
                context_blocks.append(block)
                citations.append({
                    "source": c["doc_name"],
                    "page": c["page_start"],
                    "quote": content[:200],
                    "is_primary": True
                })
        
        # Add neighbor chunks as supporting context
        if neighbor_chunks:
            context_blocks.append("\n=== SUPPORTING CONTEXT ===")
            for c in neighbor_chunks[:5]:  # Limit to 5 neighbors
                content = c.get("parent_text") or c.get("text", "")
                block = f"[{c['doc_name']} | Page {c['page_start']}]\n{content}"
                context_blocks.append(block)
                citations.append({
                    "source": c["doc_name"],
                    "page": c["page_start"],
                    "quote": content[:200],
                    "is_primary": False
                })

        full_context = "\n\n".join(context_blocks)
        
        # SAFETY: Truncate to 12k chars (~3k tokens) to fit phi3 context (4k limit)
        if len(full_context) > 12000:
            full_context = full_context[:12000] + "\n...[TRUNCATED]"
            
        return full_context, citations

