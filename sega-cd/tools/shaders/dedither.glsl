#if defined(VERTEX)
#if __VERSION__ >= 130
in vec4 VertexCoord, TexCoord;
out vec2 uv;
#else
attribute vec4 VertexCoord, TexCoord;
varying vec2 uv;
#endif
uniform mat4 MVPMatrix;
void main() { gl_Position = MVPMatrix * VertexCoord; uv = TexCoord.xy; }

#elif defined(FRAGMENT)
#ifdef GL_ES
precision highp float;
#endif
#if __VERSION__ >= 130
in vec2 uv;
out vec4 FragColor;
#define SAMPLE texture
#else
varying vec2 uv;
#define FragColor gl_FragColor
#define SAMPLE texture2D
#endif
uniform sampler2D Texture;
uniform vec2 TextureSize;
vec3 pixel(vec2 offset) { return SAMPLE(Texture, uv + offset / TextureSize).rgb; }
#include "dedither.inc"
void main() { FragColor = blendPatterns(); }
#endif
