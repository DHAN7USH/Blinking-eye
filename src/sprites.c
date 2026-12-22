/* Optional CPU acceleration for Assembly.render. Python computes the trajectories.
   Translate each tile with bilinear weights. A maximum blend keeps crossings dim. */
#include <stdint.h>
#include <math.h>

void splat(int count, int width, int height, int tw, int th,
           const uint8_t *tiles, const uint8_t *tones, const uint8_t *temp,
           const double *x, const double *y, const float *alpha,
           const float *mix, uint8_t *out) {
    float carry[tw+1];
    for (int n=0; n<count; n++) {
        if (!tones[n] || alpha[n]<=0) continue;
        float px=fminf(width-tw, fmaxf(0, x[n]*tw));
        float py=fminf(height-th, fmaxf(0, y[n]*th));
        int ix=px, iy=py;
        float fx=px-ix, fy=py-iy;
        const uint8_t *a=tiles+temp[n]*tw*th, *b=tiles+tones[n]*tw*th;
        float gain=alpha[n]*mix[n], old=alpha[n]-gain;
        for(int i=0;i<=tw;i++) carry[i]=0;
        for(int j=0;j<=th && iy+j<height;j++) {
            float prev=0;
            uint8_t *dst=out+(iy+j)*width+ix;
            for(int i=0;i<=tw && ix+i<width;i++) {
                float ink=(i<tw && j<th) ? *a++ * old + *b++ * gain : 0;
                float row=ink+fx*(prev-ink);
                uint8_t value=(uint8_t)(row+fy*(carry[i]-row)+.5f);
                if(value>dst[i]) dst[i]=value;
                carry[i]=row;
                prev=ink;
            }
        }
    }
}

/* Once the intro settles, write each atlas row straight to the ink mask.
   This avoids allocating and transposing a four-dimensional tile array. */
#include <string.h>
void grid_ink(int rows, int cols, int tw, int th, const uint8_t *tiles,
              const uint16_t *tones, uint8_t *out) {
    const int stride=tw*cols;
    for(int r=0;r<rows;r++) {
        for(int c=0;c<cols;c++) {
            const uint8_t *src=tiles+tw*th*(*tones++);
            uint8_t *dst=out+c*tw;
            for(int j=0;j<th;j++) {
                memcpy(dst+j*stride,src+j*tw,tw);
            }
        }
        out+=stride*th;
    }
}
