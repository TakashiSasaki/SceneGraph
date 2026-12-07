$exe = 'C:\LocalLLM\bin\b12751-cuda12.4\llama-cli.exe'
& $exe -m .local\weights\qwen-2b\Qwen3VL-2B-Instruct-Q4_K_M.gguf --mmproj .local\weights\qwen-2b\mmproj-Qwen3VL-2B-Instruct-F16.gguf --image experiments\001\images\synthetic\synthetic_01.png -ngl 99 -c 4096 -n 256 --temp 0 --single-turn -p 'Describe the shapes and their colors and relative positions. Return JSON.' 2>&1 | Out-File -Encoding utf8 experiments\001\results\qwen-2b\smoke.log
exit $LASTEXITCODE
