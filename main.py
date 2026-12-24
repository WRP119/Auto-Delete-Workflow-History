import os
import time
from datetime import datetime, timedelta

import requests

ACCESS_TOKEN = os.getenv("MY_ACCESS_TOKEN")
if not ACCESS_TOKEN:
    raise ValueError("环境变量 MY_ACCESS_TOKEN 未设置！")

headers = {
    "Authorization": f"Bearer {ACCESS_TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}

# 使用已认证用户身份获取仓库，避免依赖另一个容易填错的用户名 Secret。
next_page_url = "https://api.github.com/user/repos?per_page=100&affiliation=owner"
repos = []

while next_page_url:
    response = requests.get(next_page_url, headers=headers, timeout=30)
    response_data = response.json()

    if response.status_code != 200:
        raise Exception(f"获取仓库信息失败: {response.status_code} {response_data.get('message', '未知错误')}")

    repos.extend(response_data)
    next_page_url = response.links.get("next", {}).get("url")

now = datetime.utcnow()
day_before = now - timedelta(days=1)

for repo in repos:
    repo_name = repo["name"]
    repo_owner = repo["owner"]["login"]
    url = f"https://api.github.com/repos/{repo_owner}/{repo_name}/actions/runs?per_page=100"

    total_deleted = 0

    while url:
        print(f"正在处理仓库 {repo_name} 的工作流记录")
        response = requests.get(url, headers=headers, timeout=30)
        data = response.json()

        if response.status_code != 200:
            print(f"无法获取 {repo_name} 仓库的工作流记录: {response.status_code} {data.get('message', '未知错误')}")
            break

        for run in data.get("workflow_runs", []):
            run_date = datetime.strptime(run["created_at"], "%Y-%m-%dT%H:%M:%SZ")

            if run_date < day_before:
                run_id = run["id"]
                delete_url = f"https://api.github.com/repos/{repo_owner}/{repo_name}/actions/runs/{run_id}"
                delete_response = requests.delete(delete_url, headers=headers, timeout=30)

                if delete_response.status_code == 204:
                    total_deleted += 1
                    print(f"成功删除仓库 {repo_name} 的工作流记录: {run_id}")
                else:
                    print(f"删除工作流记录失败: {run_id}, 错误: {delete_response.status_code}, 返回信息: {delete_response.text}")

        url = response.links.get("next", {}).get("url")
        time.sleep(1)

    print(f"仓库 {repo_name} 总共删除了 {total_deleted} 条过期的工作流记录。")

    if total_deleted == 0:
        print(f"仓库 {repo_name} 没有删除任何记录，可能没有达到删除条件。")
