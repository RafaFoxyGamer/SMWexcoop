/* smw_chat.h - SMW EXCOOP launcher chat: tiny direct-connection text chat.
 * One peer hosts a room (TCP listen), others join by address:port. Non-blocking
 * sockets polled once per launcher frame; no threads. Plain text, not encrypted.
 */
#ifndef SMW_CHAT_H
#define SMW_CHAT_H

#ifdef __cplusplus
extern "C" {
#endif

#define SMW_CHAT_NAME_MAX 24
#define SMW_CHAT_TEXT_MAX 200

enum { SMW_CHAT_OFF = 0, SMW_CHAT_HOSTING = 1, SMW_CHAT_CONNECTING = 2, SMW_CHAT_CONNECTED = 3 };
enum { SMW_CHAT_LINE_CHAT = 0, SMW_CHAT_LINE_SELF = 1, SMW_CHAT_LINE_SYSTEM = 2 };

typedef struct {
    char name[SMW_CHAT_NAME_MAX];
    char text[SMW_CHAT_TEXT_MAX];
    int  kind;
} SmwChatLine;

int  smw_chat_host(int port);                       /* 1 = listening */
int  smw_chat_join(const char* host, int port);     /* 1 = connecting started */
void smw_chat_stop(void);
void smw_chat_poll(void);                           /* call every frame */
int  smw_chat_send(const char* my_name, const char* text);  /* 1 = sent */
int  smw_chat_mode(void);
int  smw_chat_peers(void);                          /* hosting: connected clients */
const char* smw_chat_status(void);
int  smw_chat_line_count(void);
const SmwChatLine* smw_chat_line(int index);        /* 0 = oldest */
int  smw_chat_local_ip(char* out, int cap);         /* best effort, 1 = found */

#ifdef __cplusplus
}
#endif
#endif
