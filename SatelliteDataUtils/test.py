import subprocess
import psutil
import time
import threading


def monitor_system(proc_pid, interval=1):
    """ 监控 CPU、内存、磁盘、网络使用情况 """
    try:
        process = psutil.Process(proc_pid)  # 获取目标进程
    except psutil.NoSuchProcess:
        print("Process not found!")
        return

    print(f"Monitoring process {proc_pid}...")

    while True:
        if not process.is_running():  # 进程是否结束
            print("Process has terminated.")
            break

        # 获取 CPU 和 内存使用情况
        cpu_usage = process.cpu_percent(interval=interval)
        memory_usage = process.memory_info().rss / (1024 * 1024)  # 转换为 MB

        # 获取磁盘 IO（读写字节）
        io_counters = process.io_counters()
        disk_read = io_counters.read_bytes / (1024 * 1024)  # MB
        disk_write = io_counters.write_bytes / (1024 * 1024)  # MB

        # 获取网络 IO（收发字节）
        net_io = psutil.net_io_counters()
        net_sent = net_io.bytes_sent / (1024 * 1024)  # MB
        net_recv = net_io.bytes_recv / (1024 * 1024)  # MB

        print(f"CPU: {cpu_usage:.2f}% | Memory: {memory_usage:.2f}MB | "
              f"Disk Read: {disk_read:.2f}MB | Disk Write: {disk_write:.2f}MB | "
              f"Net Sent: {net_sent:.2f}MB | Net Recv: {net_recv:.2f}MB")


def run_and_monitor(target_script):
    """ 启动目标脚本并监控其资源使用情况 """
    proc = subprocess.Popen(
        ["python", target_script],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )

    print(f"Started process: PID={proc.pid}")

    # 开启一个线程监控 CPU、内存、磁盘、网络
    monitor_thread = threading.Thread(target=monitor_system, args=(proc.pid,))
    monitor_thread.start()

    # 等待进程完成
    stdout, stderr = proc.communicate()
    print("\nProcess Output:\n", stdout)
    print("\nProcess Error:\n", stderr)
    monitor_thread.join()  # 等待监控线程结束


# 运行
if __name__ == "__main__":
    target_script = "/home/whn/guoneng/home/whn/wdaa/SatelliteDataUtils/CustomDataPipeline.py"  # 替换为你的目标脚本
    run_and_monitor(target_script)
