#ifndef PANDORA_WEPOCKET_4B_H
#define PANDORA_WEPOCKET_4B_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#if defined(__GNUC__) || defined(__clang__)
#define WEPOCKET_4B_API __attribute__((visibility("default")))
#else
#define WEPOCKET_4B_API
#endif

typedef struct wepocket_4b_model wepocket_4b_model_t;
typedef struct wepocket_4b_cache wepocket_4b_cache_t;
typedef struct pandora_runtime pandora_runtime_t;

typedef enum wepocket_4b_status {
    WEPOCKET_4B_OK = 0,
    WEPOCKET_4B_ERR_INPUT = 1,
    WEPOCKET_4B_ERR_UNSUPPORTED = 2,
    WEPOCKET_4B_ERR_BUSY = 3,
    WEPOCKET_4B_ERR_CLOSED = 4,
    WEPOCKET_4B_ERR_RESOURCE = 5,
    WEPOCKET_4B_ERR_AUTH = 6,
    WEPOCKET_4B_ERR_BACKEND = 7,
    WEPOCKET_4B_ERR_INTERNAL = 8
} wepocket_4b_status_t;

typedef int (*wepocket_4b_token_cb)(const char* utf8_delta, size_t bytes, int is_final, void* user_data);

WEPOCKET_4B_API const char* wepocket_4b_last_error(void);
WEPOCKET_4B_API void wepocket_4b_free_string(char* str);
WEPOCKET_4B_API void wepocket_4b_free_buffer(void* ptr);

WEPOCKET_4B_API wepocket_4b_status_t wepocket_4b_model_open(const char* model_dir,
                                                            const char* options_json,
                                                            wepocket_4b_model_t** out_model);

WEPOCKET_4B_API wepocket_4b_status_t wepocket_4b_model_open_with_runtime(const char* model_dir,
                                                                         const char* options_json,
                                                                         const pandora_runtime_t* runtime,
                                                                         wepocket_4b_model_t** out_model);

WEPOCKET_4B_API void wepocket_4b_model_close(wepocket_4b_model_t* model);
WEPOCKET_4B_API wepocket_4b_status_t wepocket_4b_model_query(wepocket_4b_model_t* model, char** out_json);

/* Video inspection & preprocessing via pandora-video */
WEPOCKET_4B_API wepocket_4b_status_t wepocket_4b_inspect_video(wepocket_4b_model_t* model,
                                                               const char* video_path,
                                                               char** out_json);

WEPOCKET_4B_API wepocket_4b_status_t wepocket_4b_preprocess_video(wepocket_4b_model_t* model,
                                                                  const char* video_path,
                                                                  const char* video_options_json,
                                                                  int include_frames,
                                                                  char** out_meta_json,
                                                                  uint8_t** out_rgb_frames,
                                                                  size_t* out_rgb_bytes);

WEPOCKET_4B_API wepocket_4b_status_t wepocket_4b_count_tokens(wepocket_4b_model_t* model,
                                                              wepocket_4b_cache_t* cache,
                                                              const char* request_json,
                                                              char** out_json);

WEPOCKET_4B_API wepocket_4b_status_t wepocket_4b_cache_create(wepocket_4b_model_t* model,
                                                              wepocket_4b_cache_t** out_cache);
WEPOCKET_4B_API void wepocket_4b_cache_destroy(wepocket_4b_cache_t* cache);
WEPOCKET_4B_API wepocket_4b_status_t wepocket_4b_cache_query(wepocket_4b_cache_t* cache, char** out_json);
WEPOCKET_4B_API wepocket_4b_status_t wepocket_4b_cache_reset(wepocket_4b_cache_t* cache);
WEPOCKET_4B_API wepocket_4b_status_t wepocket_4b_cache_save(wepocket_4b_cache_t* cache, const char* path);
WEPOCKET_4B_API wepocket_4b_status_t wepocket_4b_cache_load(wepocket_4b_model_t* model,
                                                            const char* path,
                                                            wepocket_4b_cache_t** out_cache);

WEPOCKET_4B_API wepocket_4b_status_t wepocket_4b_generate(wepocket_4b_model_t* model,
                                                          wepocket_4b_cache_t* cache,
                                                          const char* request_json,
                                                          wepocket_4b_token_cb on_token,
                                                          void* user_data,
                                                          char** out_result_json);

WEPOCKET_4B_API wepocket_4b_status_t wepocket_4b_decide(wepocket_4b_model_t* model,
                                                        const char* request_json,
                                                        char** out_result_json);

#ifdef __cplusplus
}
#endif

#endif /* PANDORA_WEPOCKET_4B_H */
