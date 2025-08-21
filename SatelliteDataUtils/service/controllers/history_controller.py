import os
from fastapi import HTTPException
from fastapi.responses import StreamingResponse, PlainTextResponse
from typing import Optional, List
from collections import deque
from datetime import datetime, timedelta

# 假设日志文件存储在某个目录中
LOG_DIR = "log"
MAX_PREVIEW_LINES = 1000


def paginate_items(items: List[str], page: int, page_size: int) -> List[str]:
    if page is None or page_size is None:
        return items
    start = (page - 1) * page_size
    end = start + page_size
    if end > len(items):
        end = len(items)
    return {
        "total_num": len(items),
        "items": items[start:end]
    }


async def list_import_history(data_type: Optional[str] = None, pipeline_id: Optional[str] = None,
                              date: Optional[str] = None,
                              days: Optional[int] = None,
                              page: Optional[int] = None,
                              page_size: Optional[int] = None):
    try:
        files = (f for f in os.listdir(LOG_DIR) if f.endswith(".log"))

        if not data_type and not pipeline_id and not date and not days:
            paginated_files = paginate_items(list(files), page, page_size)
            return {"query_history": paginated_files['items'],
                    "total_num": paginated_files['total_num']}

        filtered_files = []
        current_date = datetime.now()

        for file_name in files:
            file_name_not_ext, _ = os.path.splitext(file_name)
            log_data_type, log_id, log_date = file_name_not_ext.split("_")

            # 检查文件日期是否在指定的天数范围内
            if days is not None and days:
                file_date = datetime.strptime(log_date, "%Y%m%dT%H%M%S")
                if (current_date - file_date) > timedelta(days=days):
                    continue

            if data_type is not None and data_type and data_type != log_data_type:
                continue
            if pipeline_id is not None and pipeline_id and pipeline_id != log_id:
                continue
            # 处理日期过滤
            if date is not None and date:
                try:
                    # 如果 date 是 "%Y%m%dT%H%M%S" 格式
                    filter_date = datetime.strptime(date, "%Y%m%dT%H%M%S")
                    if log_date != date:
                        continue
                except ValueError:
                    # 如果 date 是 "%Y%m%d" 格式
                    filter_date = datetime.strptime(date, "%Y%m%d")
                    log_file_date = datetime.strptime(log_date, "%Y%m%dT%H%M%S")
                    if filter_date.date() != log_file_date.date():
                        continue
            filtered_files.append(file_name)

        paginated_files = paginate_items(filtered_files, page, page_size)
        return {"query_history": paginated_files['items'],
                "total_num": paginated_files['total_num']}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


async def get_history_log_file(log_file_name: str, preview: bool = False):
    file_path = os.path.join(LOG_DIR, log_file_name)
    if os.path.exists(file_path):
        if preview:
            try:
                with open(file_path, mode="r") as file:
                    # 使用 deque 来只保留最后的 MAX_PREVIEW_LINES 行
                    lines = deque(file, maxlen=MAX_PREVIEW_LINES)
                return PlainTextResponse(''.join(lines), media_type="text/plain")
            except Exception as e:
                raise HTTPException(status_code=500, detail=str(e))
        else:
            def iterfile():
                with open(file_path, mode="rb") as file_like:
                    yield from file_like

            return StreamingResponse(iterfile(), media_type="application/octet-stream",
                                     headers={"Content-Disposition": f"attachment; filename={log_file_name}"})
