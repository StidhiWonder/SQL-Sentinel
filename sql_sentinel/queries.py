from dataclasses import dataclass


@dataclass(frozen=True)
class Query:
    key: str
    title: str
    columns: tuple[str, ...]
    sql: str


# Όλα τα διαγνωστικά ερωτήματα είναι σταθερά, μόνο για ανάγνωση και χωρίς SQL text.
QUERIES = (
    Query("server", "Server overview", ("Version", "Edition", "Started at (server local)"), """
        SELECT CONVERT(nvarchar(128), SERVERPROPERTY('ProductVersion')),
               CONVERT(nvarchar(128), SERVERPROPERTY('Edition')), sqlserver_start_time
        FROM sys.dm_os_sys_info
    """),
    Query("memory", "SQL process memory", ("Physical memory used MB", "Low physical memory",
                                           "Low virtual memory"), """
        SELECT physical_memory_in_use_kb / 1024, process_physical_memory_low,
               process_virtual_memory_low FROM sys.dm_os_process_memory
    """),
    Query("databases", "Databases", ("Database", "State", "Recovery", "Compatibility"), """
        SELECT TOP (100) name, state_desc, recovery_model_desc, compatibility_level
        FROM sys.databases ORDER BY name
    """),
    Query("queries", "Cached queries by average elapsed time",
          ("Query hash", "Executions", "Average elapsed ms", "Average CPU ms"), """
        SELECT TOP (20) CONVERT(varchar(18), query_hash, 1), execution_count,
               CONVERT(decimal(19,2), total_elapsed_time / 1000.0 / NULLIF(execution_count,0)),
               CONVERT(decimal(19,2), total_worker_time / 1000.0 / NULLIF(execution_count,0))
        FROM sys.dm_exec_query_stats WHERE execution_count > 0
        ORDER BY total_elapsed_time / 1.0 / execution_count DESC
    """),
    Query("blocking", "Current blocked requests", ("Session", "Blocker", "Wait type", "Wait ms"), """
        SELECT TOP (50) session_id, blocking_session_id, wait_type, wait_time
        FROM sys.dm_exec_requests WHERE blocking_session_id <> 0
        ORDER BY wait_time DESC
    """),
    Query("deadlocks", "Deadlock counter (raw cumulative)", ("Counter instance", "Raw count"), """
        SELECT instance_name, cntr_value FROM sys.dm_os_performance_counters
        WHERE counter_name = 'Number of Deadlocks/sec' AND instance_name = '_Total'
          AND RTRIM(object_name) LIKE '%:Locks'
    """),
    Query("backups", "Latest recorded full backups (local msdb)", ("Database", "Last full (server local)"), """
        SELECT TOP (100) d.name, MAX(b.backup_finish_date)
        FROM sys.databases AS d LEFT JOIN msdb.dbo.backupset AS b
          ON b.database_name = d.name AND b.type = 'D' AND b.is_copy_only = 0
        WHERE d.database_id <> 2 GROUP BY d.name ORDER BY d.name
    """),
)
