/* SMW EXCOOP: in-game language (English / Portugues-BR). The launcher writes smw_language.txt. */
#ifndef SMW_I18N_H
#define SMW_I18N_H
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif
int SmwI18n_Lang(void);                                   /* 0 = English, 1 = Portugues (Brasil) */
const char *SmwTr(const char *english);                   /* translated text, or the English text */
void SmwI18n_Ascii(const char *utf8, char *out, size_t n); /* accents removed, for the 5x7 overlay font */
#ifdef __cplusplus
}
#endif
#endif
